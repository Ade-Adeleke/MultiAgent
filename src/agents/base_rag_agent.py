"""
Base RAG Agent for specialized domain knowledge retrieval.

This module provides the foundation for domain-specific RAG agents
that can answer questions using company documentation.
"""

from typing import List, Dict, Any, Optional
from langchain.schema import Document
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain.vectorstores import Chroma
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.document_loaders import DirectoryLoader, TextLoader
from langchain.prompts import ChatPromptTemplate
from langchain.schema.runnable import RunnablePassthrough
from langchain.schema.output_parser import StrOutputParser
try:
    from langfuse.decorators import observe
except ImportError:
    # Fallback decorator if langfuse decorators not available
    def observe(name=None):
        def decorator(func):
            return func
        return decorator
import os
import logging

logger = logging.getLogger(__name__)


class BaseRAGAgent:
    """
    Base class for domain-specific RAG agents.
    
    Provides common functionality for document loading, vector store creation,
    and question answering using retrieval-augmented generation.
    """
    
    def __init__(
        self, 
        domain_name: str,
        documents_path: str,
        llm: ChatOpenAI,
        embeddings: OpenAIEmbeddings,
        collection_name: Optional[str] = None
    ):
        self.domain_name = domain_name
        self.documents_path = documents_path
        self.llm = llm
        self.embeddings = embeddings
        self.collection_name = collection_name or f"{domain_name.lower()}_docs"
        
        # Initialize components
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            length_function=len
        )
        
        self.vectorstore = None
        self.retriever = None
        self.qa_chain = None
        
        # Load documents and setup RAG pipeline
        self._setup_rag_pipeline()
    
    def _load_documents(self) -> List[Document]:
        """Load documents from the specified directory."""
        try:
            loader = DirectoryLoader(
                self.documents_path,
                glob="**/*.md",
                loader_cls=TextLoader,
                loader_kwargs={"encoding": "utf-8"}
            )
            documents = loader.load()
            logger.info(f"Loaded {len(documents)} documents for {self.domain_name}")
            return documents
        except Exception as e:
            logger.error(f"Error loading documents for {self.domain_name}: {str(e)}")
            return []
    
    def _create_vector_store(self, documents: List[Document]) -> Chroma:
        """Create vector store from documents."""
        try:
            # Split documents into chunks
            texts = self.text_splitter.split_documents(documents)
            logger.info(f"Split documents into {len(texts)} chunks for {self.domain_name}")
            
            # Create vector store
            vectorstore = Chroma.from_documents(
                documents=texts,
                embedding=self.embeddings,
                collection_name=self.collection_name
            )
            
            logger.info(f"Created vector store for {self.domain_name}")
            return vectorstore
            
        except Exception as e:
            logger.error(f"Error creating vector store for {self.domain_name}: {str(e)}")
            raise
    
    def _create_qa_prompt(self) -> ChatPromptTemplate:
        """Create the question-answering prompt template."""
        system_message = f"""You are a helpful {self.domain_name} specialist assistant. 
        Use the following context from company documentation to answer questions accurately and helpfully.
        
        Guidelines:
        - Only answer based on the provided context
        - If the context doesn't contain relevant information, say so clearly
        - Provide specific, actionable information when possible
        - Reference relevant policies or procedures when applicable
        - Be concise but comprehensive
        
        Context: {{context}}
        """
        
        human_message = "Question: {question}"
        
        return ChatPromptTemplate.from_messages([
            ("system", system_message),
            ("human", human_message)
        ])
    
    def _setup_rag_pipeline(self):
        """Set up the complete RAG pipeline."""
        try:
            # Load and process documents
            documents = self._load_documents()
            if not documents:
                raise ValueError(f"No documents found for {self.domain_name}")
            
            # Create vector store and retriever
            self.vectorstore = self._create_vector_store(documents)
            self.retriever = self.vectorstore.as_retriever(
                search_type="similarity",
                search_kwargs={"k": 5}
            )
            
            # Create QA chain
            prompt = self._create_qa_prompt()
            
            self.qa_chain = (
                {"context": self.retriever, "question": RunnablePassthrough()}
                | prompt
                | self.llm
                | StrOutputParser()
            )
            
            logger.info(f"RAG pipeline setup complete for {self.domain_name}")
            
        except Exception as e:
            logger.error(f"Error setting up RAG pipeline for {self.domain_name}: {str(e)}")
            raise
    
    @observe(name="rag_agent_answer_question")
    def answer_question(self, question: str) -> Dict[str, Any]:
        """
        Answer a question using the RAG pipeline.
        
        Args:
            question: The user's question
            
        Returns:
            Dictionary containing the answer and metadata
        """
        try:
            if not self.qa_chain:
                raise ValueError(f"RAG pipeline not initialized for {self.domain_name}")
            
            # Get relevant documents for context
            relevant_docs = self.retriever.get_relevant_documents(question)
            
            # Generate answer
            answer = self.qa_chain.invoke(question)
            
            # Prepare response with metadata
            response = {
                "answer": answer,
                "domain": self.domain_name,
                "sources": [doc.metadata.get("source", "Unknown") for doc in relevant_docs],
                "num_sources": len(relevant_docs),
                "confidence": self._calculate_confidence(relevant_docs, question)
            }
            
            logger.info(f"Generated answer for {self.domain_name} question")
            return response
            
        except Exception as e:
            logger.error(f"Error answering question for {self.domain_name}: {str(e)}")
            return {
                "answer": f"I apologize, but I encountered an error while processing your {self.domain_name.lower()} question. Please try again or contact support.",
                "domain": self.domain_name,
                "sources": [],
                "num_sources": 0,
                "confidence": "low",
                "error": str(e)
            }
    
    def _calculate_confidence(self, docs: List[Document], question: str) -> str:
        """Calculate confidence level based on retrieved documents."""
        if not docs:
            return "low"
        elif len(docs) >= 3:
            return "high"
        else:
            return "medium"
    
    def get_stats(self) -> Dict[str, Any]:
        """Get statistics about the RAG agent."""
        try:
            doc_count = len(self.vectorstore.get()["ids"]) if self.vectorstore else 0
            return {
                "domain": self.domain_name,
                "document_count": doc_count,
                "collection_name": self.collection_name,
                "status": "ready" if self.qa_chain else "not_initialized"
            }
        except Exception as e:
            logger.error(f"Error getting stats for {self.domain_name}: {str(e)}")
            return {
                "domain": self.domain_name,
                "status": "error",
                "error": str(e)
            }
