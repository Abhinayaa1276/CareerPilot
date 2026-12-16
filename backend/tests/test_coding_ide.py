"""Comprehensive verification tests for the Coding Assessment IDE (Python, C, Java, Sandbox, Admin CRUD)."""
from __future__ import annotations

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.module2 import AssessmentResult
from app.models.user import User


def _student_headers(client, email: str = "coder@example.com") -> dict[str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Dev Student", "email": email, "password": "Password123!"},
    )
    assert reg.status_code == 201
    with SessionLocal() as db:
        u = db.query(User).filter(User.email == email).first()
        u.email_verified = True
        db.commit()
    login = client.post(
        "/api/auth/student/login",
        json={"email": email, "password": "Password123!", "remember_me": True},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def _admin_headers(client, email: str = "codingadmin@example.com") -> dict[str, str]:
    with SessionLocal() as db:
        db.add(
            User(
                full_name="Coding Admin",
                email=email,
                password_hash=hash_password("AdminPass123!"),
                role="admin",
                is_active=True,
                email_verified=True,
            )
        )
        db.commit()
    login = client.post(
        "/api/auth/admin/login",
        json={"email": email, "password": "AdminPass123!"},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_coding_auth_hidden_protection_and_admin_crud(client):
    assert client.get("/api/coding/questions").status_code == 401
    s_headers = _student_headers(client, "stud1@example.com")
    a_headers = _admin_headers(client, "admin1@example.com")

    # Students cannot access admin coding routes
    assert client.get("/api/admin/coding/questions", headers=s_headers).status_code == 403

    # Admin creates a new coding question with 1 sample + 2 hidden test cases
    create_res = client.post(
        "/api/admin/coding/questions",
        headers=a_headers,
        json={
            "title": "Double the Input Integer",
            "description": "Read an integer N and print 2*N.",
            "input_format": "Single integer N.",
            "output_format": "Print 2*N.",
            "constraints": "-1000 <= N <= 1000",
            "sample_input": "7",
            "sample_output": "14",
            "difficulty": "easy",
            "category": "Functions",
            "marks": 12,
            "time_limit_seconds": 3,
            "attempt_limit": 1,
            "is_published": True,
            "test_cases": [
                {"input_data": "7", "expected_output": "14", "is_sample": True, "is_hidden": False, "order_index": 1},
                {"input_data": "15", "expected_output": "30", "is_sample": False, "is_hidden": True, "order_index": 2},
                {"input_data": "-4", "expected_output": "-8", "is_sample": False, "is_hidden": True, "order_index": 3},
            ],
        },
    )
    assert create_res.status_code == 201
    q_id = create_res.json()["id"]

    # Student detail response MUST NOT reveal hidden test case values ("15", "30", "-4", "-8")
    detail = client.get(f"/api/coding/questions/{q_id}", headers=s_headers)
    assert detail.status_code == 200
    d_json = detail.json()
    assert d_json["hidden_test_cases_count"] == 2
    assert len(d_json["sample_test_cases"]) == 1
    assert "30" not in str(d_json["sample_test_cases"])

    # Unpublish hides it from students
    unpub = client.patch(
        f"/api/admin/coding/questions/{q_id}/publish",
        headers=a_headers,
        json={"is_published": False},
    )
    assert unpub.status_code == 200
    assert client.get(f"/api/coding/questions/{q_id}", headers=s_headers).status_code == 404

    # Republish and delete test
    client.patch(f"/api/admin/coding/questions/{q_id}/publish", headers=a_headers, json={"is_published": True})
    assert client.get(f"/api/coding/questions/{q_id}", headers=s_headers).status_code == 200
    assert client.delete(f"/api/admin/coding/questions/{q_id}", headers=a_headers).status_code == 200


def test_python_real_execution_errors_timeout_sandbox_and_scoring(client):
    s_headers = _student_headers(client, "py@example.com")
    q_list = client.get("/api/coding/questions", headers=s_headers).json()
    even_q = next(q for q in q_list if q["slug"] == "sum-of-even-elements-array")

    # 1. Run Code with correct Python solution on sample input
    good_py = (
        "import sys\n"
        "data = list(map(int, sys.stdin.read().split()))\n"
        "n = data[0]\n"
        "print(sum(x for x in data[1:1+n] if x % 2 == 0))\n"
    )
    run_ok = client.post(
        "/api/coding/run",
        headers=s_headers,
        json={"question_id": even_q["id"], "language": "python", "source_code": good_py},
    )
    assert run_ok.status_code == 200
    r_ok = run_ok.json()
    assert r_ok["execution_status"] == "completed"
    assert r_ok["sample_passed"] is True
    assert r_ok["stdout"].strip() == "12"

    # 2. Practice Mode custom input
    run_custom = client.post(
        "/api/coding/run",
        headers=s_headers,
        json={
            "question_id": even_q["id"],
            "language": "python",
            "source_code": good_py,
            "use_custom_input": True,
            "custom_input": "4\n2 2 2 1",
        },
    )
    assert run_custom.status_code == 200
    assert run_custom.json()["stdout"].strip() == "6"

    # 3. Runtime / syntax error never reports passed
    run_err = client.post(
        "/api/coding/run",
        headers=s_headers,
        json={"question_id": even_q["id"], "language": "python", "source_code": "print(1/0)"},
    )
    assert run_err.status_code == 200
    assert run_err.json()["execution_status"] == "runtime_error"
    assert run_err.json()["sample_passed"] is False
    assert "ZeroDivisionError" in run_err.json()["stderr"]

    # 4. Sandbox isolation: SECRET_KEY stripped + filesystem/socket blocked
    secret_probe = client.post(
        "/api/coding/run",
        headers=s_headers,
        json={
            "question_id": even_q["id"],
            "language": "python",
            "source_code": "import os\nprint(os.environ.get('SECRET_KEY', 'STRIPPED'))",
        },
    )
    assert secret_probe.status_code == 200
    assert secret_probe.json()["stdout"].strip() == "STRIPPED"

    socket_probe = client.post(
        "/api/coding/run",
        headers=s_headers,
        json={
            "question_id": even_q["id"],
            "language": "python",
            "source_code": "import socket\ns = socket.socket()\ns.connect(('127.0.0.1', 80))",
        },
    )
    assert socket_probe.status_code == 200
    assert socket_probe.json()["execution_status"] == "runtime_error"

    # 5. Infinite loop hits timeout cleanly (using a short 1s question)
    a_headers = _admin_headers(client, "timeoutadmin@example.com")
    q_to = client.post(
        "/api/admin/coding/questions",
        headers=a_headers,
        json={
            "title": "Timeout Check",
            "description": "Echo the standard input line cleanly.",
            "input_format": "Single line",
            "output_format": "Single line",
            "constraints": "1s limit",
            "sample_input": "hi",
            "sample_output": "hi",
            "difficulty": "easy",
            "category": "Loops",
            "marks": 10,
            "time_limit_seconds": 1,
            "attempt_limit": 1,
            "test_cases": [
                {"input_data": "hi", "expected_output": "hi", "is_sample": True, "is_hidden": False},
                {"input_data": "bye", "expected_output": "bye", "is_sample": False, "is_hidden": True},
            ],
        },
    ).json()

    run_timeout = client.post(
        "/api/coding/run",
        headers=s_headers,
        json={"question_id": q_to["id"], "language": "python", "source_code": "while True:\n    pass"},
    )
    assert run_timeout.status_code == 200
    assert run_timeout.json()["execution_status"] == "timeout"

    # 6. Partial score + hidden protection on Submit Solution (passes 1/2 cases)
    partial_sub = client.post(
        "/api/coding/submit",
        headers=s_headers,
        json={
            "question_id": q_to["id"],
            "language": "python",
            "source_code": "print('hi')",
            "mode": "practice",
        },
    )
    assert partial_sub.status_code == 200
    p_data = partial_sub.json()
    assert p_data["passed_test_cases"] == 1
    assert p_data["total_test_cases"] == 2
    assert p_data["score"] == 5.0
    assert p_data["execution_status"] == "partial"
    hidden_case = next(tc for tc in p_data["test_results"] if tc["is_hidden"])
    assert hidden_case["input_data"] is None
    assert hidden_case["expected_output"] is None

    # 7. Assessment mode submission persists AssessmentResult and enforces attempt_limit=1
    assess_sub = client.post(
        "/api/coding/submit",
        headers=s_headers,
        json={
            "question_id": q_to["id"],
            "language": "python",
            "source_code": "import sys\nprint(sys.stdin.read().strip())",
            "mode": "assessment",
            "time_taken_seconds": 45,
        },
    )
    assert assess_sub.status_code == 200
    assert assess_sub.json()["execution_status"] == "passed"
    assert assess_sub.json()["score"] == 10.0

    dup_assess = client.post(
        "/api/coding/submit",
        headers=s_headers,
        json={
            "question_id": q_to["id"],
            "language": "python",
            "source_code": "import sys\nprint(sys.stdin.read().strip())",
            "mode": "assessment",
        },
    )
    assert dup_assess.status_code == 409

    with SessionLocal() as db:
        assert db.query(AssessmentResult).filter(AssessmentResult.assessment_category == "coding").count() == 1


def test_c_and_java_compilation_execution_and_missing_compiler_honesty(client, monkeypatch):
    s_headers = _student_headers(client, "cjava@example.com")
    q = client.get("/api/coding/questions", headers=s_headers).json()[0]

    # When gcc/javac are missing and CODE_SANDBOX_URL is unset, backend returns honest engine_unavailable
    monkeypatch.setattr("app.services.code_executor._find_c_compiler", lambda: None)
    monkeypatch.setattr("app.services.code_executor._find_java_tools", lambda: (None, None))
    c_missing = client.post(
        "/api/coding/run",
        headers=s_headers,
        json={"question_id": q["id"], "language": "c", "source_code": "#include <stdio.h>\nint main(){return 0;}"},
    )
    assert c_missing.status_code == 200
    assert c_missing.json()["execution_status"] == "engine_unavailable"

    j_missing = client.post(
        "/api/coding/run",
        headers=s_headers,
        json={"question_id": q["id"], "language": "java", "source_code": "public class Main { public static void main(String[] a){} }"},
    )
    assert j_missing.status_code == 200
    assert j_missing.json()["execution_status"] == "engine_unavailable"

    # Verify C compile error & Java execution flows through sandbox command pipeline
    monkeypatch.setattr("app.services.code_executor._find_c_compiler", lambda: "gcc")
    monkeypatch.setattr("app.services.code_executor._find_java_tools", lambda: ("javac", "java"))

    def fake_subprocess(cmd, *, cwd, env, stdin_data, timeout_seconds):
        # Verify scrubbed env never carries SECRET_KEY
        assert "SECRET_KEY" not in env
        if cmd[0] == "gcc":
            return 1, "", "main.c:3: error: expected ';'", 15, False
        if cmd[0] == "javac":
            return 0, "", "", 25, False
        if cmd[0] == "java":
            return 0, "12\n", "", 30, False
        return 0, "", "", 10, False

    monkeypatch.setattr("app.services.code_executor._run_subprocess_safe", fake_subprocess)

    c_err = client.post(
        "/api/coding/run",
        headers=s_headers,
        json={"question_id": q["id"], "language": "c", "source_code": "int main(){ bad }"},
    )
    assert c_err.status_code == 200
    assert c_err.json()["execution_status"] == "compile_error"
    assert "expected ';'" in c_err.json()["compile_output"]

    java_ok = client.post(
        "/api/coding/run",
        headers=s_headers,
        json={"question_id": q["id"], "language": "java", "source_code": "public class Main { public static void main(String[] args) {} }"},
    )
    assert java_ok.status_code == 200
    assert java_ok.json()["execution_status"] == "completed"
    assert java_ok.json()["sample_passed"] is True
