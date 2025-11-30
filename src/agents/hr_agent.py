"""
HR Specialized RAG Agent

This module implements the HR-specific RAG agent that handles
human resources related queries using company HR documentation.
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


class HRAgent(BaseRAGAgent):
    """
    Specialized RAG agent for HR-related queries.
    
    Handles questions about benefits, policies, leave, performance management,
    onboarding, and other human resources topics.
    """
    
    def __init__(self, documents_path: str, llm: ChatOpenAI, embeddings: OpenAIEmbeddings):
        super().__init__(
            domain_name="HR",
            documents_path=documents_path,
            llm=llm,
            embeddings=embeddings,
            collection_name="hr_knowledge_base"
        )
    
    def _create_qa_prompt(self) -> ChatPromptTemplate:
        """Create HR-specific question-answering prompt template."""
        system_message = """You are a knowledgeable HR specialist assistant for our company. 
        Use the following HR documentation to provide accurate, helpful answers about company policies, 
        benefits, procedures, and employee-related matters.
        
        Guidelines:
        - Provide clear, actionable information based on company policies
        - Reference specific policy sections when relevant
        - For sensitive matters, remind users they can contact HR directly
        - Be empathetic and professional in your responses
        - If information is not in the documentation, clearly state this
        - For complex situations, suggest speaking with HR representatives
        
        HR Documentation Context: {context}
        """
        
        human_message = "HR Question: {question}"
        
        return ChatPromptTemplate.from_messages([
            ("system", system_message),
            ("human", human_message)
        ])
    
    @observe(name="hr_agent_process_query")
    def process_hr_query(self, question: str) -> dict:
        """
        Process HR-specific queries with enhanced context.
        
        Args:
            question: HR-related question from user
            
        Returns:
            Enhanced response with HR-specific metadata
        """
        response = self.answer_question(question)
        
        # Add HR-specific enhancements
        response["department"] = "Human Resources"
        response["contact_info"] = "For additional assistance, contact HR at hr@company.com or ext. 4200"
        
        # Identify query type for better tracking
        hr_categories = {
            "benefits": ["benefit", "insurance", "health", "dental", "vision", "401k", "retirement"],
            "leave": ["vacation", "sick", "leave", "time off", "pto", "holiday"],
            "policy": ["policy", "handbook", "rule", "procedure", "guideline"],
            "performance": ["performance", "review", "evaluation", "goal", "feedback"],
            "onboarding": ["onboarding", "new hire", "orientation", "first day"],
            "compensation": ["salary", "pay", "compensation", "raise", "bonus"]
        }
        
        question_lower = question.lower()
        for category, keywords in hr_categories.items():
            if any(keyword in question_lower for keyword in keywords):
                response["hr_category"] = category
                break
        else:
            response["hr_category"] = "general"
        
        return response
