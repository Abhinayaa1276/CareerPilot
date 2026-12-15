from fastapi import APIRouter
from app.api.routes import auth, students, careers, skills, assessments, roadmaps, resources, progress, chatbot

api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])
api_router.include_router(students.router, prefix="/students", tags=["Student Profile"])
api_router.include_router(careers.router, prefix="/careers", tags=["Careers"])
api_router.include_router(skills.router, prefix="/skills", tags=["Skills"])
api_router.include_router(assessments.router, prefix="/assessments", tags=["Assessments"])
api_router.include_router(roadmaps.router, prefix="/roadmaps", tags=["Roadmaps"])
api_router.include_router(resources.router, prefix="/resources", tags=["Learning Resources"])
api_router.include_router(progress.router, prefix="/progress", tags=["Progress"])
api_router.include_router(chatbot.router, prefix="/chatbot", tags=["Career Chatbot"])
