"""
IT/Tech Support Specialized RAG Agent

This module implements the IT-specific RAG agent that handles
technical support queries using company IT documentation.
"""

from .base_rag_agent import BaseRAGAgent
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain.prompts import ChatPromptTemplate
try:
    from langfuse.decorators import observe
except ImportError:
    # Fallback decorator if langfuse decorators not available
    def observe(name=None):
        def decorator(func):
            return func
        return decorator
import logging

logger = logging.getLogger(__name__)


class TechAgent(BaseRAGAgent):
    """
    Specialized RAG agent for IT/technical support queries.
    
    Handles questions about software, hardware, network issues, security,
    system access, and other technical support topics.
    """
    
    def __init__(self, documents_path: str, llm: ChatOpenAI, embeddings: OpenAIEmbeddings):
        super().__init__(
            domain_name="IT",
            documents_path=documents_path,
            llm=llm,
            embeddings=embeddings,
            collection_name="tech_knowledge_base"
        )
    
    def _create_qa_prompt(self) -> ChatPromptTemplate:
        """Create IT-specific question-answering prompt template."""
        system_message = """You are an expert IT support specialist for our company. 
        Use the following technical documentation to provide accurate, step-by-step solutions 
        for IT-related issues and questions.
        
        Guidelines:
        - Provide clear, actionable troubleshooting steps
        - Include specific system names, procedures, and contact information when available
        - For security-related issues, emphasize proper protocols
        - Suggest escalation to IT helpdesk when appropriate
        - Be precise with technical terminology and procedures
        - If the issue requires hands-on support, direct users to appropriate channels
        
        IT Documentation Context: {context}
        """
        
        human_message = "IT Support Question: {question}"
        
        return ChatPromptTemplate.from_messages([
            ("system", system_message),
            ("human", human_message)
        ])
    
    @observe(name="tech_agent_process_query")
    def process_tech_query(self, question: str) -> dict:
        """
        Process IT-specific queries with enhanced technical context.
        
        Args:
            question: IT-related question from user
            
        Returns:
            Enhanced response with IT-specific metadata
        """
        response = self.answer_question(question)
        
        # Add IT-specific enhancements
        response["department"] = "IT Support"
        response["contact_info"] = "For immediate assistance, contact IT Helpdesk at ext. 4357 or it-help@company.com"
        response["escalation"] = "For urgent issues, call 24/7 support line or submit critical ticket"
        
        # Identify technical category for better tracking
        tech_categories = {
            "password": ["password", "login", "account", "authentication", "locked"],
            "software": ["software", "application", "program", "install", "update"],
            "hardware": ["computer", "laptop", "printer", "monitor", "hardware"],
            "network": ["network", "internet", "wifi", "connection", "vpn"],
            "security": ["security", "virus", "malware", "phishing", "breach"],
            "email": ["email", "outlook", "mail", "calendar", "teams"],
            "access": ["access", "permission", "rights", "folder", "drive"]
        }
        
        question_lower = question.lower()
        for category, keywords in tech_categories.items():
            if any(keyword in question_lower for keyword in keywords):
                response["tech_category"] = category
                break
        else:
            response["tech_category"] = "general"
        
        # Add priority level based on keywords
        high_priority_keywords = ["down", "critical", "urgent", "security", "breach", "virus"]
        if any(keyword in question_lower for keyword in high_priority_keywords):
            response["priority"] = "high"
        else:
            response["priority"] = "normal"
        
        return response
