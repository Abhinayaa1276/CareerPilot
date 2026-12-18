import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  Bot,
  Check,
  Copy,
  History,
  Loader2,
  MessageSquarePlus,
  RefreshCw,
  Send,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
  Trash2,
  User,
} from "lucide-react";
import { chatbotApi, module2Api } from "../../services/api";
import { SearchFilterInput } from "../SearchFilterInput";

const CHAT_MODES = [
  { id: "auto", label: "Auto Assistant" },
  { id: "coding", label: "Coding (C/Python/Java)" },
  { id: "interview", label: "Mock Interview" },
  { id: "learning", label: "Learning Tutor" },
  { id: "assessment", label: "Assessments" },
  { id: "career", label: "Career & Roadmaps" },
];

const STARTER_PROMPTS = [
  "What should I learn next based on my profile?",
  "Write a Python program to reverse a string with complexity.",
  "Analyze my skill gaps for Java Developer.",
  "Practice an HR interview with me — ask one question.",
  "Explain SQL joins with examples.",
  "What does a Business Analyst do?",
];

function renderInlineFormatting(text) {
  const tokens = text.split(/(`[^`]+`|\*\*[^*]+\*\*)/g);
  return tokens.map((part, idx) => {
    if (part.startsWith("`") && part.endsWith("`") && part.length >= 2) {
      return (
        <code
          key={idx}
          className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[12px] text-royal-700"
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    if (part.startsWith("**") && part.endsWith("**") && part.length >= 4) {
      return (
        <strong key={idx} className="font-semibold text-navy-900">
          {part.slice(2, -2)}
        </strong>
      );
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

function CodeBlock({ language, code }) {
  const [copied, setCopied] = useState(false);

  const handleCopy = () => {
    navigator.clipboard?.writeText(code);
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1800);
  };

  return (
    <div className="my-2.5 overflow-hidden rounded-xl border border-slate-700 bg-slate-900 text-slate-100">
      <div className="flex items-center justify-between border-b border-slate-800 bg-slate-950 px-3 py-1.5 text-[11px] text-slate-400">
        <span className="font-mono uppercase text-cyan-300">{language || "code"}</span>
        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex items-center gap-1 rounded px-2 py-0.5 text-slate-300 hover:bg-slate-800"
        >
          {copied ? <Check className="h-3 w-3 text-emerald-400" /> : <Copy className="h-3 w-3" />}
          {copied ? "Copied" : "Copy"}
        </button>
      </div>
      <pre className="overflow-x-auto p-3.5 font-mono text-xs leading-relaxed">
        <code>{code}</code>
      </pre>
    </div>
  );
}

function MarkdownBlock({ text }) {
  const lines = text.split("\n");
  const elements = [];
  let idx = 0;

  while (idx < lines.length) {
    const line = lines[idx];
    const trimmed = line.trim();

    // Markdown table block
    if (trimmed.startsWith("|") && idx + 1 < lines.length && lines[idx + 1].trim().startsWith("|")) {
      const tableLines = [];
      while (idx < lines.length && lines[idx].trim().startsWith("|")) {
        tableLines.push(lines[idx].trim());
        idx += 1;
      }
      const parseCells = (row) =>
        row
          .replace(/^\|/, "")
          .replace(/\|$/, "")
          .split("|")
          .map((c) => c.trim());
      const headers = parseCells(tableLines[0]);
      const dataRows = tableLines.slice(2).map(parseCells);
      elements.push(
        <div key={`tbl-${idx}`} className="my-2 overflow-x-auto rounded-lg border border-slate-200">
          <table className="min-w-full divide-y divide-slate-200 text-xs">
            <thead className="bg-slate-50">
              <tr>
                {headers.map((h, hIdx) => (
                  <th key={hIdx} className="px-3 py-2 text-left font-bold text-navy-900">
                    {renderInlineFormatting(h)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 bg-white">
              {dataRows.map((row, rIdx) => (
                <tr key={rIdx}>
                  {row.map((cell, cIdx) => (
                    <td key={cIdx} className="px-3 py-2 text-slate-700">
                      {renderInlineFormatting(cell)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
      continue;
    }

    if (trimmed.startsWith("### ")) {
      elements.push(
        <h4 key={idx} className="mt-3 mb-1 font-display text-sm font-bold text-navy-900">
          {renderInlineFormatting(trimmed.slice(4))}
        </h4>
      );
    } else if (trimmed.startsWith("## ") || trimmed.startsWith("# ")) {
      const content = trimmed.startsWith("## ") ? trimmed.slice(3) : trimmed.slice(2);
      elements.push(
        <h3 key={idx} className="mt-3 mb-1.5 font-display text-base font-bold text-navy-900">
          {renderInlineFormatting(content)}
        </h3>
      );
    } else if (/^[-*]\s+/.test(trimmed)) {
      elements.push(
        <div key={idx} className="flex items-start gap-2 pl-1">
          <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-royal-600" />
          <span>{renderInlineFormatting(trimmed.replace(/^[-*]\s+/, ""))}</span>
        </div>
      );
    } else if (/^\d+\.\s+/.test(trimmed)) {
      const match = trimmed.match(/^(\d+\.)\s+(.*)$/);
      elements.push(
        <div key={idx} className="flex items-start gap-2 pl-1">
          <span className="font-semibold text-royal-700 shrink-0">{match?.[1]}</span>
          <span>{renderInlineFormatting(match?.[2] || trimmed)}</span>
        </div>
      );
    } else if (trimmed === "") {
      elements.push(<div key={idx} className="h-1.5" />);
    } else {
      elements.push(<p key={idx}>{renderInlineFormatting(line)}</p>);
    }
    idx += 1;
  }

  return <div className="space-y-1 text-sm leading-relaxed">{elements}</div>;
}

function FormattedMessage({ content }) {
  const segments = [];
  const fenceRegex = /```([a-zA-Z0-9_+-]*)\n([\s\S]*?)```/g;
  let lastIndex = 0;
  let match;

  while ((match = fenceRegex.exec(content || "")) !== null) {
    if (match.index > lastIndex) {
      segments.push({ type: "text", value: content.slice(lastIndex, match.index) });
    }
    segments.push({ type: "code", language: match[1], value: match[2].replace(/\n$/, "") });
    lastIndex = fenceRegex.lastIndex;
  }
  if (lastIndex < (content || "").length) {
    segments.push({ type: "text", value: content.slice(lastIndex) });
  }

  return (
    <div>
      {segments.map((seg, i) =>
        seg.type === "code" ? (
          <CodeBlock key={i} language={seg.language} code={seg.value} />
        ) : (
          <MarkdownBlock key={i} text={seg.value} />
        )
      )}
    </div>
  );
}

export function AdvancedChatbotPanel({ studentName }) {
  const [conversations, setConversations] = useState([]);
  const [activeConvId, setActiveConvId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [historyOpen, setHistoryOpen] = useState(true);

  const [mode, setMode] = useState("auto");
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [streamingText, setStreamingText] = useState("");
  const [error, setError] = useState("");
  const [lastFailedText, setLastFailedText] = useState("");
  const [copiedId, setCopiedId] = useState(null);
  const [pendingApproval, setPendingApproval] = useState(null);
  const [approvalBusy, setApprovalBusy] = useState(false);
  const [turnStatusNote, setTurnStatusNote] = useState("");

  const [historySearch, setHistorySearch] = useState("");
  const bottomRef = useRef(null);

  const refreshConversations = useCallback(async () => {
    try {
      const list = await chatbotApi.listConversations();
      setConversations(list || []);
      return list || [];
    } catch {
      return [];
    }
  }, []);

  const loadConversation = useCallback(async (convId) => {
    if (!convId) {
      setActiveConvId(null);
      setMessages([]);
      return;
    }
    setError("");
    try {
      const detail = await chatbotApi.getConversation(convId);
      setActiveConvId(detail.id);
      setMessages(detail.messages || []);
    } catch (err) {
      setError(err.message || "Unable to load conversation.");
    }
  }, []);

  useEffect(() => {
    refreshConversations().then((list) => {
      if (list.length > 0) {
        loadConversation(list[0].id);
      }
    });
  }, [refreshConversations, loadConversation]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, streamingText]);

  const handleNewChat = () => {
    setActiveConvId(null);
    setMessages([]);
    setError("");
    setLastFailedText("");
    setStreamingText("");
    setPendingApproval(null);
    setTurnStatusNote("");
  };

  const handleDeleteConversation = async (convId, event) => {
    event?.stopPropagation();
    try {
      await chatbotApi.deleteConversation(convId);
      const nextList = await refreshConversations();
      if (activeConvId === convId) {
        if (nextList.length > 0) {
          await loadConversation(nextList[0].id);
        } else {
          handleNewChat();
        }
      }
    } catch (err) {
      setError(err.message || "Failed to delete conversation.");
    }
  };

  const handleSend = async (customText) => {
    const text = (customText ?? input).trim();
    if (!text || sending) return;

    setInput("");
    setError("");
    setLastFailedText("");
    setSending(true);
    setStreamingText("");
    setPendingApproval(null);
    setTurnStatusNote("");

    const tempUserId = `temp-user-${Date.now()}`;
    setMessages((prev) => [
      ...prev,
      {
        id: tempUserId,
        role: "user",
        message: text,
        created_at: new Date().toISOString(),
      },
    ]);

    try {
      const doneEvent = await chatbotApi.streamChat(
        {
          message: text,
          conversation_id: activeConvId || undefined,
          mode,
        },
        (delta) => setStreamingText((prev) => prev + delta)
      );

      setStreamingText("");
      setPendingApproval(doneEvent?.pending_approval || null);
      if (doneEvent?.status && doneEvent.status !== "completed" && doneEvent.status !== "guardrail") {
        setTurnStatusNote(`Execution status: ${doneEvent.status}`);
      }
      if (doneEvent?.conversation_id) {
        await refreshConversations();
        await loadConversation(doneEvent.conversation_id);
      } else {
        await refreshConversations();
      }
    } catch (err) {
      setStreamingText("");
      setLastFailedText(text);
      setError(err.message || "Unable to get a response from CareerPilot AI.");
      setMessages((prev) => prev.filter((m) => m.id !== tempUserId));
    } finally {
      setSending(false);
    }
  };

  const handleRegenerate = async () => {
    if (!activeConvId || sending) return;
    setSending(true);
    setError("");
    try {
      const regenRes = await chatbotApi.regenerate({ conversation_id: activeConvId, mode });
      setPendingApproval(regenRes?.pending_approval || null);
      await loadConversation(activeConvId);
      await refreshConversations();
    } catch (err) {
      setError(err.message || "Failed to regenerate response.");
    } finally {
      setSending(false);
    }
  };

  const handleFeedback = async (msgId, rating) => {
    if (typeof msgId !== "number") return;
    try {
      const updated = await chatbotApi.submitFeedback(msgId, rating);
      setMessages((prev) => prev.map((m) => (m.id === msgId ? updated : m)));
    } catch {
      // Ignore silent feedback failure
    }
  };

  const handleCopyMessage = (msg) => {
    navigator.clipboard?.writeText(msg.message);
    setCopiedId(msg.id);
    window.setTimeout(() => setCopiedId(null), 1600);
  };

  const handleKeyDown = (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      handleSend();
    }
  };

  const handleApprovalDecision = async (decision) => {
    if (!pendingApproval) return;
    if (!pendingApproval.approval_token) {
      setPendingApproval(null);
      return;
    }
    setApprovalBusy(true);
    setError("");
    try {
      const res = await module2Api.confirmAgentApproval({
        approval_token: pendingApproval.approval_token,
        decision,
      });
      setPendingApproval(null);
      setTurnStatusNote(
        res?.message || (decision === "approve" ? "Action confirmed and applied." : "Pending action cancelled.")
      );
    } catch (err) {
      setError(err.message || "Unable to submit approval decision.");
    } finally {
      setApprovalBusy(false);
    }
  };

  return (
    <div className="rounded-2xl border border-slate-200 bg-white overflow-hidden shadow-soft flex flex-col lg:flex-row min-h-[680px] max-h-[820px]">
      {/* Conversation History Sidebar */}
      {historyOpen && (
        <aside className="w-full lg:w-72 border-b lg:border-b-0 lg:border-r border-slate-200 bg-slate-50/80 flex flex-col max-h-60 lg:max-h-none">
          <div className="p-3.5 border-b border-slate-200 space-y-2">
            <button
              type="button"
              onClick={handleNewChat}
              className="w-full inline-flex items-center justify-center gap-1.5 rounded-xl bg-gradient-to-r from-royal-600 to-navy-800 px-3 py-2 text-xs font-semibold text-white shadow-soft hover:shadow-glow"
            >
              <MessageSquarePlus className="h-4 w-4" />
              New Chat
            </button>
            <SearchFilterInput
              value={historySearch}
              onChange={setHistorySearch}
              placeholder="Search chats..."
            />
          </div>

          <div className="flex-1 overflow-y-auto p-2.5 space-y-1.5">
            {(() => {
              const q = historySearch.trim().toLowerCase();
              const visibleConvs = conversations.filter(
                (conv) => !q || (conv.title || "").toLowerCase().includes(q)
              );
              if (visibleConvs.length === 0) {
                return (
                  <p className="px-2 py-4 text-center text-xs text-slate-500">
                    {conversations.length === 0
                      ? "No previous conversations yet."
                      : "No conversations match your search."}
                  </p>
                );
              }
              return visibleConvs.map((conv) => {
                const active = activeConvId === conv.id;
                return (
                  <div
                    key={conv.id}
                    onClick={() => loadConversation(conv.id)}
                    className={`group flex items-center justify-between gap-2 rounded-xl px-3 py-2.5 text-left cursor-pointer transition-colors ${
                      active
                        ? "bg-white border border-royal-200 text-navy-900 shadow-sm"
                        : "hover:bg-white/80 text-slate-600"
                    }`}
                  >
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-xs font-semibold">{conv.title}</p>
                      <p className="truncate text-[10px] text-slate-400">
                        {conv.last_agent_used || "careerpilot_ai"} • {conv.message_count} msgs
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={(e) => handleDeleteConversation(conv.id, e)}
                      className="rounded p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                      aria-label="Delete conversation"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                );
              });
            })()}
          </div>
        </aside>
      )}

      {/* Main Conversation Pane */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Chat Toolbar */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 bg-white px-4 py-3">
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setHistoryOpen((prev) => !prev)}
              className="rounded-lg border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-50"
              title="Toggle conversation history"
            >
              <History className="h-4 w-4" />
            </button>
            <div>
              <h2 className="font-display text-sm font-bold text-navy-900 flex items-center gap-1.5">
                <Sparkles className="h-4 w-4 text-royal-600" />
                CareerPilot AI Assistant
              </h2>
              <p className="text-[11px] text-slate-500">
                Multi-agent conversational assistant with profile memory &amp; coding support
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <select
              value={mode}
              onChange={(e) => setMode(e.target.value)}
              className="rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-semibold text-navy-900"
              aria-label="Assistant mode"
            >
              {CHAT_MODES.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.label}
                </option>
              ))}
            </select>

            {activeConvId && (
              <button
                type="button"
                onClick={(e) => handleDeleteConversation(activeConvId, e)}
                className="rounded-xl border border-rose-200 bg-rose-50 px-2.5 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-100"
              >
                Clear Chat
              </button>
            )}
          </div>
        </div>

        {/* Messages Area */}
        <div className="flex-1 overflow-y-auto p-4 sm:p-6 space-y-4 bg-slate-50/40">
          {messages.length === 0 && !streamingText ? (
            <div className="mx-auto max-w-2xl py-8 text-center space-y-5">
              <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-royal-50 text-royal-600 border border-royal-100">
                <Bot className="h-6 w-6" />
              </div>
              <div>
                <h3 className="font-display text-lg font-bold text-navy-900">
                  Hi {studentName || "there"} — How can I help today?
                </h3>
                <p className="mt-1 text-xs text-slate-500">
                  Ask general knowledge questions, C/Python/Java coding help, HR/technical mock interviews, aptitude prep, or personalized CareerPilot guidance.
                </p>
              </div>

              <div className="grid gap-2 sm:grid-cols-2 text-left">
                {STARTER_PROMPTS.map((prompt) => (
                  <button
                    key={prompt}
                    type="button"
                    onClick={() => handleSend(prompt)}
                    className="rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-xs font-medium text-navy-900 hover:border-royal-300 hover:bg-royal-50/50 transition-colors"
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <>
              {messages.map((msg, idx) => {
                const isUser = msg.role === "user";
                const isLastAssistant =
                  !isUser && idx === messages.length - 1 && !streamingText;
                return (
                  <div
                    key={msg.id}
                    className={`flex gap-3 ${isUser ? "justify-end" : "justify-start"}`}
                  >
                    {!isUser && (
                      <div className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-royal-600 to-navy-800 text-white">
                        <Bot className="h-4 w-4" />
                      </div>
                    )}

                    <div
                      className={`max-w-3xl rounded-2xl px-4 py-3 ${
                        isUser
                          ? "bg-royal-600 text-white"
                          : "border border-slate-200 bg-white text-slate-800 shadow-sm"
                      }`}
                    >
                      {isUser ? (
                        <p className="whitespace-pre-wrap text-sm">{msg.message}</p>
                      ) : (
                        <FormattedMessage content={msg.message} />
                      )}

                      <div
                        className={`mt-2 flex flex-wrap items-center justify-between gap-2 pt-2 border-t text-[10px] ${
                          isUser ? "border-royal-500/40 text-blue-100" : "border-slate-100 text-slate-400"
                        }`}
                      >
                        <div className="flex items-center gap-2">
                          <span>
                            {msg.created_at
                              ? new Date(msg.created_at).toLocaleTimeString([], {
                                  hour: "2-digit",
                                  minute: "2-digit",
                                })
                              : ""}
                          </span>
                          {!isUser && msg.agent_used && (
                            <span className="rounded-full bg-royal-50 px-2 py-0.5 font-semibold text-royal-700">
                              {msg.agent_used}
                            </span>
                          )}
                        </div>

                        {!isUser && (
                          <div className="flex items-center gap-1.5">
                            <button
                              type="button"
                              onClick={() => handleCopyMessage(msg)}
                              className="inline-flex items-center gap-1 rounded px-1.5 py-0.5 hover:bg-slate-100 text-slate-500"
                              title="Copy response"
                            >
                              {copiedId === msg.id ? (
                                <Check className="h-3 w-3 text-emerald-600" />
                              ) : (
                                <Copy className="h-3 w-3" />
                              )}
                              Copy
                            </button>
                            {isLastAssistant && (
                              <button
                                type="button"
                                onClick={handleRegenerate}
                                disabled={sending}
                                className="inline-flex items-center gap-1 rounded px-1.5 py-0.5 hover:bg-slate-100 text-slate-500 disabled:opacity-50"
                                title="Regenerate response"
                              >
                                <RefreshCw className="h-3 w-3" />
                                Regenerate
                              </button>
                            )}
                            <button
                              type="button"
                              onClick={() => handleFeedback(msg.id, "up")}
                              className={`rounded p-1 hover:bg-slate-100 ${
                                msg.feedback === "up" ? "text-emerald-600" : "text-slate-400"
                              }`}
                              aria-label="Thumbs up"
                            >
                              <ThumbsUp className="h-3 w-3" />
                            </button>
                            <button
                              type="button"
                              onClick={() => handleFeedback(msg.id, "down")}
                              className={`rounded p-1 hover:bg-slate-100 ${
                                msg.feedback === "down" ? "text-rose-600" : "text-slate-400"
                              }`}
                              aria-label="Thumbs down"
                            >
                              <ThumbsDown className="h-3 w-3" />
                            </button>
                          </div>
                        )}
                      </div>
                    </div>

                    {isUser && (
                      <div className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-navy-900 text-white">
                        <User className="h-4 w-4" />
                      </div>
                    )}
                  </div>
                );
              })}

              {streamingText && (
                <div className="flex gap-3 justify-start">
                  <div className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-royal-600 to-navy-800 text-white">
                    <Bot className="h-4 w-4" />
                  </div>
                  <div className="max-w-3xl rounded-2xl border border-slate-200 bg-white px-4 py-3 text-slate-800 shadow-sm">
                    <FormattedMessage content={streamingText} />
                  </div>
                </div>
              )}

              {sending && !streamingText && (
                <div className="flex items-center gap-2 text-xs text-slate-500 pl-11">
                  <Loader2 className="h-4 w-4 animate-spin text-royal-600" />
                  Orchestrating CareerPilot AI response...
                </div>
              )}
            </>
          )}
          {pendingApproval && (
            <div className="rounded-2xl border border-amber-300 bg-amber-50 p-4 space-y-2 shadow-sm">
              <p className="text-xs font-bold uppercase tracking-wide text-amber-800">
                Confirmation Required ({pendingApproval.action_name || "Profile Action"})
              </p>
              <p className="text-xs text-amber-900">
                {pendingApproval.proposed_summary || "Confirm this CareerPilot action before applying changes."}
              </p>
              <div className="flex flex-wrap gap-2 pt-1">
                {pendingApproval.approval_token ? (
                  <>
                    <button
                      type="button"
                      disabled={approvalBusy}
                      onClick={() => handleApprovalDecision("approve")}
                      className="rounded-lg bg-amber-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-amber-800 disabled:opacity-50"
                    >
                      {approvalBusy ? "Processing..." : "Confirm Change"}
                    </button>
                    <button
                      type="button"
                      disabled={approvalBusy}
                      onClick={() => handleApprovalDecision("reject")}
                      className="rounded-lg border border-amber-300 bg-white px-3 py-1.5 text-xs font-semibold text-amber-800 hover:bg-amber-100 disabled:opacity-50"
                    >
                      Cancel
                    </button>
                  </>
                ) : (
                  <button
                    type="button"
                    onClick={() => setPendingApproval(null)}
                    className="rounded-lg border border-amber-300 bg-white px-3 py-1.5 text-xs font-semibold text-amber-800"
                  >
                    Dismiss
                  </button>
                )}
              </div>
            </div>
          )}

          {turnStatusNote && (
            <div className="rounded-xl border border-slate-200 bg-slate-100 px-3 py-1.5 text-[11px] font-medium text-slate-700">
              {turnStatusNote}
            </div>
          )}

          <div ref={bottomRef} />
        </div>

        {/* Error & Retry Banner */}
        {error && (
          <div className="border-t border-rose-200 bg-rose-50 px-4 py-2 text-xs text-rose-800 flex items-center justify-between gap-2">
            <span>{error}</span>
            {lastFailedText && (
              <button
                type="button"
                onClick={() => handleSend(lastFailedText)}
                className="rounded-lg bg-rose-700 px-3 py-1 font-semibold text-white hover:bg-rose-800"
              >
                Retry
              </button>
            )}
          </div>
        )}

        {/* Composer */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleSend();
          }}
          className="border-t border-slate-200 bg-white p-3 sm:p-4"
        >
          <div className="flex items-end gap-2">
            <textarea
              rows={2}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Ask anything — programming, interviews, skill gaps, roadmaps, or general questions... (Enter to send, Shift+Enter for new line)"
              className="flex-1 resize-none rounded-xl border border-slate-200 bg-slate-50/70 px-3.5 py-2.5 text-sm focus:border-royal-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-royal-100"
            />
            <button
              type="submit"
              disabled={sending || !input.trim()}
              className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-royal-600 to-navy-800 px-4 py-3 text-sm font-semibold text-white shadow-soft hover:shadow-glow disabled:opacity-50"
            >
              <Send className="h-4 w-4" />
              <span className="hidden sm:inline">Send</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
