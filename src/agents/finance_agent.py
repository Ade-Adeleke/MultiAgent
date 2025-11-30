"""
Finance Specialized RAG Agent

This module implements the Finance-specific RAG agent that handles
financial queries using company finance documentation.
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


class FinanceAgent(BaseRAGAgent):
    """
    Specialized RAG agent for finance-related queries.
    
    Handles questions about expenses, budgets, financial reporting,
    procurement, accounting procedures, and other finance topics.
    """
    
    def __init__(self, documents_path: str, llm: ChatOpenAI, embeddings: OpenAIEmbeddings):
        super().__init__(
            domain_name="Finance",
            documents_path=documents_path,
            llm=llm,
            embeddings=embeddings,
            collection_name="finance_knowledge_base"
        )
    
    def _create_qa_prompt(self) -> ChatPromptTemplate:
        """Create Finance-specific question-answering prompt template."""
        system_message = """You are a knowledgeable Finance specialist for our company. 
        Use the following financial documentation to provide accurate information about 
        company financial policies, procedures, and requirements.
        
        Guidelines:
        - Provide specific policy references and approval requirements
        - Include relevant dollar amounts, timelines, and procedures
        - For complex financial matters, suggest consulting with Finance team
        - Be precise about compliance and regulatory requirements
        - Reference specific forms, systems, or processes when applicable
        - Emphasize proper documentation and approval workflows
        
        Finance Documentation Context: {context}
        """
        
        human_message = "Finance Question: {question}"
        
        return ChatPromptTemplate.from_messages([
            ("system", system_message),
            ("human", human_message)
        ])
    
    @observe(name="finance_agent_process_query")
    def process_finance_query(self, question: str) -> dict:
        """
        Process Finance-specific queries with enhanced context.
        
        Args:
            question: Finance-related question from user
            
        Returns:
            Enhanced response with Finance-specific metadata
        """
        response = self.answer_question(question)
        
        # Add Finance-specific enhancements
        response["department"] = "Finance"
        response["contact_info"] = "For additional support, contact Finance at finance@company.com or ext. 4300"
        
        # Identify finance category for better tracking
        finance_categories = {
            "expenses": ["expense", "reimbursement", "receipt", "travel", "meal"],
            "budget": ["budget", "allocation", "forecast", "planning"],
            "procurement": ["purchase", "vendor", "contract", "approval", "requisition"],
            "reporting": ["report", "statement", "analysis", "dashboard", "metrics"],
            "payroll": ["payroll", "salary", "pay", "direct deposit", "tax"],
            "accounting": ["accounting", "journal", "ledger", "reconciliation", "audit"],
            "compliance": ["compliance", "sox", "audit", "regulation", "policy"]
        }
        
        question_lower = question.lower()
        for category, keywords in finance_categories.items():
            if any(keyword in question_lower for keyword in keywords):
                response["finance_category"] = category
                break
        else:
            response["finance_category"] = "general"
        
        # Add urgency level based on financial keywords
        urgent_keywords = ["urgent", "deadline", "audit", "compliance", "overdue"]
        if any(keyword in question_lower for keyword in urgent_keywords):
            response["urgency"] = "high"
        else:
            response["urgency"] = "normal"
        
        return response
