"""
Multi-Agent Customer Support System

This module implements the main orchestration system that coordinates
between the intent classifier and specialized RAG agents.
"""

import os
from typing import Dict, Any, Optional
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langfuse import Langfuse
try:
    from langfuse.decorators import observe
except ImportError:
    # Fallback decorator if langfuse decorators not available
    def observe(name=None):
        def decorator(func):
            return func
        return decorator
import logging

from agents.orchestrator import OrchestratorAgent
from agents.hr_agent import HRAgent
from agents.tech_agent import TechAgent
from agents.finance_agent import FinanceAgent

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class MultiAgentSystem:
    """
    Main orchestration system for multi-agent customer support.
    
    Coordinates between intent classification and specialized RAG agents
    to provide accurate, domain-specific responses to user queries.
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize the multi-agent system.
        
        Args:
            config: Configuration dictionary with API keys and settings
        """
        self.config = config
        
        # Initialize LangFuse for observability
        self.langfuse = Langfuse(
            public_key=config.get("LANGFUSE_PUBLIC_KEY"),
            secret_key=config.get("LANGFUSE_SECRET_KEY"),
            host=config.get("LANGFUSE_HOST", "https://cloud.langfuse.com")
        )
        
        # Initialize LLM and embeddings
        self.llm = ChatOpenAI(
            api_key=config.get("OPENAI_API_KEY"),
            model="gpt-4",
            temperature=0.1
        )
        
        self.embeddings = OpenAIEmbeddings(
            api_key=config.get("OPENAI_API_KEY")
        )
        
        # Initialize orchestrator
        self.orchestrator = OrchestratorAgent(self.llm)
        
        # Initialize specialized agents
        self.agents = {}
        self._initialize_agents()
        
        logger.info("Multi-agent system initialized successfully")
    
    def _initialize_agents(self):
        """Initialize all specialized RAG agents."""
        try:
            # HR Agent
            hr_docs_path = os.path.join(os.path.dirname(__file__), "..", "data", "hr_docs")
            self.agents["hr_agent"] = HRAgent(hr_docs_path, self.llm, self.embeddings)
            
            # Tech Agent
            tech_docs_path = os.path.join(os.path.dirname(__file__), "..", "data", "tech_docs")
            self.agents["tech_agent"] = TechAgent(tech_docs_path, self.llm, self.embeddings)
            
            # Finance Agent
            finance_docs_path = os.path.join(os.path.dirname(__file__), "..", "data", "finance_docs")
            self.agents["finance_agent"] = FinanceAgent(finance_docs_path, self.llm, self.embeddings)
            
            logger.info("All specialized agents initialized")
            
        except Exception as e:
            logger.error(f"Error initializing agents: {str(e)}")
            raise
    
    @observe(name="multi_agent_process_query")
    def process_query(self, query: str, user_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Process a user query through the multi-agent system.
        
        Args:
            query: User's question or request
            user_id: Optional user identifier for tracking
            
        Returns:
            Complete response with answer and metadata
        """
        try:
            # Step 1: Classify intent
            intent = self.orchestrator.classify_intent(query)
            
            # Step 2: Route to appropriate agent
            routing_info = self.orchestrator.route_query(query, intent)
            
            # Step 3: Get response from specialized agent
            target_agent = routing_info["target_agent"]
            
            if target_agent in self.agents:
                # Use specialized agent
                if target_agent == "hr_agent":
                    agent_response = self.agents[target_agent].process_hr_query(query)
                elif target_agent == "tech_agent":
                    agent_response = self.agents[target_agent].process_tech_query(query)
                elif target_agent == "finance_agent":
                    agent_response = self.agents[target_agent].process_finance_query(query)
                else:
                    agent_response = self.agents[target_agent].answer_question(query)
            else:
                # Fallback for general queries
                agent_response = self._handle_general_query(query)
            
            # Step 4: Compile final response
            final_response = {
                "query": query,
                "intent": intent,
                "routing": routing_info,
                "response": agent_response,
                "user_id": user_id,
                "system_info": {
                    "version": "1.0.0",
                    "agent_used": target_agent,
                    "processing_time": "calculated_by_langfuse"
                }
            }
            
            logger.info(f"Successfully processed query with intent: {intent}")
            return final_response
            
        except Exception as e:
            logger.error(f"Error processing query: {str(e)}")
            return self._create_error_response(query, str(e), user_id)
    
    def _handle_general_query(self, query: str) -> Dict[str, Any]:
        """Handle general queries that don't fit specific domains."""
        return {
            "answer": "I understand you have a general question. For the best assistance, please contact the appropriate department directly:\n\n" +
                     "• HR questions: hr@company.com or ext. 4200\n" +
                     "• IT support: it-help@company.com or ext. 4357\n" +
                     "• Finance matters: finance@company.com or ext. 4300\n\n" +
                     "You can also try rephrasing your question to be more specific about the department or topic.",
            "domain": "General",
            "sources": [],
            "num_sources": 0,
            "confidence": "medium"
        }
    
    def _create_error_response(self, query: str, error: str, user_id: Optional[str]) -> Dict[str, Any]:
        """Create standardized error response."""
        return {
            "query": query,
            "intent": "ERROR",
            "routing": {"error": "system_error"},
            "response": {
                "answer": "I apologize, but I encountered a technical issue while processing your request. Please try again in a moment or contact support directly.",
                "domain": "System",
                "sources": [],
                "num_sources": 0,
                "confidence": "low",
                "error": error
            },
            "user_id": user_id,
            "system_info": {
                "version": "1.0.0",
                "status": "error"
            }
        }
    
    def get_system_stats(self) -> Dict[str, Any]:
        """Get comprehensive system statistics."""
        stats = {
            "system_status": "operational",
            "agents": {}
        }
        
        for agent_name, agent in self.agents.items():
            try:
                stats["agents"][agent_name] = agent.get_stats()
            except Exception as e:
                stats["agents"][agent_name] = {"status": "error", "error": str(e)}
        
        return stats
    
    def health_check(self) -> Dict[str, Any]:
        """Perform system health check."""
        health_status = {
            "overall_status": "healthy",
            "components": {
                "orchestrator": "healthy",
                "llm": "healthy",
                "embeddings": "healthy",
                "agents": {}
            },
            "issues": []
        }
        
        # Check each agent
        for agent_name, agent in self.agents.items():
            try:
                agent_stats = agent.get_stats()
                if agent_stats.get("status") == "ready":
                    health_status["components"]["agents"][agent_name] = "healthy"
                else:
                    health_status["components"]["agents"][agent_name] = "unhealthy"
                    health_status["issues"].append(f"{agent_name}: {agent_stats.get('error', 'Unknown issue')}")
            except Exception as e:
                health_status["components"]["agents"][agent_name] = "error"
                health_status["issues"].append(f"{agent_name}: {str(e)}")
        
        # Set overall status based on issues
        if health_status["issues"]:
            health_status["overall_status"] = "degraded" if len(health_status["issues"]) < len(self.agents) else "unhealthy"
        
        return health_status
