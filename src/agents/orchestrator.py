"""
Orchestrator Agent for Multi-Agent Customer Support System

This module implements the main orchestrator that classifies user queries
and routes them to appropriate specialized RAG agents.
"""

from typing import Dict, Any, Optional
from langchain.schema import BaseMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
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


class OrchestratorAgent:
    """
    Orchestrator agent that classifies user intent and routes queries to specialized agents.
    
    Uses LangChain's ChatOpenAI for intent classification with structured prompting
    to ensure reliable routing decisions.
    """
    
    def __init__(self, llm: ChatOpenAI):
        self.llm = llm
        self.classification_prompt = self._create_classification_prompt()
        
    def _create_classification_prompt(self) -> ChatPromptTemplate:
        """Create the prompt template for intent classification."""
        system_message = """You are an intelligent query classifier for a corporate support system.
        
        Your job is to analyze user queries and classify them into one of these categories:
        - HR: Human resources questions (benefits, policies, leave, performance, onboarding)
        - IT: Technical support questions (software, hardware, network, security, systems)
        - FINANCE: Financial questions (expenses, budgets, reporting, procurement, accounting)
        - GENERAL: Questions that don't fit the above categories or need general information
        
        Respond with ONLY the category name (HR, IT, FINANCE, or GENERAL).
        
        Examples:
        - "How do I reset my password?" -> IT
        - "What's our vacation policy?" -> HR
        - "How do I submit an expense report?" -> FINANCE
        - "What's the company address?" -> GENERAL
        """
        
        human_message = "Classify this query: {query}"
        
        return ChatPromptTemplate.from_messages([
            ("system", system_message),
            ("human", human_message)
        ])
    
    @observe(name="orchestrator_classify_intent")
    def classify_intent(self, query: str) -> str:
        """
        Classify the user's query intent.
        
        Args:
            query: The user's question or request
            
        Returns:
            The classified intent category (HR, IT, FINANCE, or GENERAL)
        """
        try:
            # Format the prompt with the user query
            messages = self.classification_prompt.format_messages(query=query)
            
            # Get classification from LLM
            response = self.llm.invoke(messages)
            intent = response.content.strip().upper()
            
            # Validate the response
            valid_intents = ["HR", "IT", "FINANCE", "GENERAL"]
            if intent not in valid_intents:
                logger.warning(f"Invalid intent classification: {intent}. Defaulting to GENERAL")
                intent = "GENERAL"
                
            logger.info(f"Classified query intent: {intent}")
            return intent
            
        except Exception as e:
            logger.error(f"Error in intent classification: {str(e)}")
            return "GENERAL"  # Default fallback
    
    @observe(name="orchestrator_route_query")
    def route_query(self, query: str, intent: str) -> Dict[str, Any]:
        """
        Route the query to the appropriate agent based on intent.
        
        Args:
            query: The user's question
            intent: The classified intent category
            
        Returns:
            Dictionary containing routing information
        """
        routing_map = {
            "HR": "hr_agent",
            "IT": "tech_agent", 
            "FINANCE": "finance_agent",
            "GENERAL": "general_agent"
        }
        
        target_agent = routing_map.get(intent, "general_agent")
        
        routing_info = {
            "query": query,
            "intent": intent,
            "target_agent": target_agent,
            "confidence": "high" if intent != "GENERAL" else "medium"
        }
        
        logger.info(f"Routing query to {target_agent} with intent {intent}")
        return routing_info
