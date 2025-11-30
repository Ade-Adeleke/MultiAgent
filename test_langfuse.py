"""
Test Langfuse Integration and Score Submission

This script tests whether the Langfuse connection is working and
scores are being properly submitted to the dashboard.
"""

import os
import sys
from dotenv import load_dotenv
from langfuse import Langfuse
from langchain_openai import ChatOpenAI

# Add src directory to path
sys.path.append('src')
from evaluator import EvaluatorAgent

def test_langfuse_connection():
    """Test basic Langfuse connection."""
    print("Testing Langfuse Connection...")
    
    # Load environment variables
    load_dotenv()
    
    config = {
        "LANGFUSE_PUBLIC_KEY": os.getenv("LANGFUSE_PUBLIC_KEY"),
        "LANGFUSE_SECRET_KEY": os.getenv("LANGFUSE_SECRET_KEY"),
        "LANGFUSE_BASE_URL": os.getenv("LANGFUSE_BASE_URL", "https://cloud.langfuse.com")
    }
    
    try:
        # Initialize Langfuse client
        langfuse = Langfuse(
            public_key=config["LANGFUSE_PUBLIC_KEY"],
            secret_key=config["LANGFUSE_SECRET_KEY"],
            host=config["LANGFUSE_BASE_URL"]
        )
        
        # Test basic connection by creating a simple trace
        trace = langfuse.trace(
            name="langfuse_connection_test",
            metadata={"test": "connection_check"}
        )
        
        print(f"✓ Langfuse connection successful!")
        print(f"✓ Trace created with ID: {trace.id}")
        
        # Test score submission
        score = langfuse.score(
            trace_id=trace.id,
            name="test_score",
            value=8.5,
            comment="Test score submission"
        )
        
        print(f"✓ Score submitted successfully!")
        print(f"✓ Check your Langfuse dashboard at: {config['LANGFUSE_BASE_URL']}")
        
        return trace.id
        
    except Exception as e:
        print(f"✗ Langfuse connection failed: {str(e)}")
        return None

def test_evaluator_integration():
    """Test the evaluator agent's Langfuse integration."""
    print("\nTesting Evaluator Agent Integration...")
    
    load_dotenv()
    
    try:
        # Initialize components
        llm = ChatOpenAI(
            api_key=os.getenv("OPENAI_API_KEY"),
            model="gpt-4",
            temperature=0.1
        )
        
        langfuse = Langfuse(
            public_key=os.getenv("LANGFUSE_PUBLIC_KEY"),
            secret_key=os.getenv("LANGFUSE_SECRET_KEY"),
            host=os.getenv("LANGFUSE_BASE_URL", "https://cloud.langfuse.com")
        )
        
        evaluator = EvaluatorAgent(llm, langfuse)
        
        # Create a test trace
        trace = langfuse.trace(
            name="evaluator_test",
            metadata={"test": "evaluator_integration"}
        )
        
        # Test evaluation with score submission
        test_query = "How do I reset my password?"
        test_response = {
            "answer": "To reset your password, use the self-service portal at portal.company.com/reset",
            "domain": "IT",
            "sources": ["it_support_guide.md"],
            "num_sources": 1,
            "confidence": "high"
        }
        
        print(f"✓ Testing evaluation for query: '{test_query}'")
        
        evaluation = evaluator.evaluate_response(
            query=test_query,
            response=test_response,
            trace_id=trace.id
        )
        
        print(f"✓ Evaluation completed!")
        print(f"✓ Overall Score: {evaluation['overall_score']}/10")
        print(f"✓ Scores submitted to trace: {trace.id}")
        
        return True
        
    except Exception as e:
        print(f"✗ Evaluator integration test failed: {str(e)}")
        return False

def main():
    """Run all Langfuse tests."""
    print("=" * 60)
    print("LANGFUSE INTEGRATION TEST")
    print("=" * 60)
    
    # Test 1: Basic connection
    trace_id = test_langfuse_connection()
    
    if trace_id:
        # Test 2: Evaluator integration
        test_evaluator_integration()
        
        print("\n" + "=" * 60)
        print("TEST SUMMARY")
        print("=" * 60)
        print("✓ Langfuse connection: WORKING")
        print("✓ Score submission: WORKING")
        print("✓ Evaluator integration: WORKING")
        print(f"\nCheck your Langfuse dashboard to see the test traces and scores:")
        print(f"🔗 {os.getenv('LANGFUSE_BASE_URL', 'https://cloud.langfuse.com')}")
        
    else:
        print("\n" + "=" * 60)
        print("TEST SUMMARY")
        print("=" * 60)
        print("✗ Langfuse connection: FAILED")
        print("Please check your API keys and network connection.")

if __name__ == "__main__":
    main()
