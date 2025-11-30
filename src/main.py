"""
Main entry point for the Multi-Agent Customer Support System

This script demonstrates the complete workflow of the multi-agent system
including intent classification, routing, and response generation with evaluation.
"""

import os
import sys
import json
from dotenv import load_dotenv
from typing import Dict, Any

# Add src directory to path for imports
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from multi_agent_system import MultiAgentSystem
from evaluator import EvaluatorAgent
from langchain_openai import ChatOpenAI
from langfuse import Langfuse

# Load environment variables
load_dotenv()


def load_config() -> Dict[str, Any]:
    """Load configuration from environment variables."""
    config = {
        "OPENAI_API_KEY": os.getenv("OPENAI_API_KEY"),
        "LANGFUSE_PUBLIC_KEY": os.getenv("LANGFUSE_PUBLIC_KEY"),
        "LANGFUSE_SECRET_KEY": os.getenv("LANGFUSE_SECRET_KEY"),
        "LANGFUSE_BASE_URL": os.getenv("LANGFUSE_BASE_URL", "https://cloud.langfuse.com")
    }
    
    # Validate required keys
    missing_keys = [key for key, value in config.items() if not value]
    if missing_keys:
        raise ValueError(f"Missing required environment variables: {missing_keys}")
    
    return config


def load_test_queries() -> list:
    """Load test queries from JSON file."""
    test_file = os.path.join(os.path.dirname(__file__), "..", "test_queries.json")
    with open(test_file, 'r') as f:
        data = json.load(f)
    return data["test_queries"]


def run_single_query_demo(system: MultiAgentSystem, evaluator: EvaluatorAgent):
    """Demonstrate processing a single query."""
    print("\n" + "="*60)
    print("SINGLE QUERY DEMONSTRATION")
    print("="*60)
    
    query = "How do I reset my password?"
    print(f"Query: {query}")
    
    # Process query
    response = system.process_query(query, user_id="demo_user")
    
    # Display results
    print(f"\nIntent Classification: {response['intent']}")
    print(f"Routed to Agent: {response['routing']['target_agent']}")
    print(f"Answer: {response['response']['answer']}")
    print(f"Sources: {response['response']['num_sources']} documents")
    print(f"Confidence: {response['response']['confidence']}")
    
    # Evaluate response
    evaluation = evaluator.evaluate_response(query, response['response'])
    print(f"\nEvaluation Score: {evaluation['overall_score']}/10")
    print(f"Domain: {evaluation['domain']}")


def run_batch_testing(system: MultiAgentSystem, evaluator: EvaluatorAgent):
    """Run batch testing with test queries."""
    print("\n" + "="*60)
    print("BATCH TESTING WITH EVALUATION")
    print("="*60)
    
    test_queries = load_test_queries()
    results = []
    
    print(f"Processing {len(test_queries)} test queries...\n")
    
    for i, test_case in enumerate(test_queries[:5], 1):  # Process first 5 for demo
        query = test_case["query"]
        expected_intent = test_case["expected_intent"]
        
        print(f"{i}. Query: {query}")
        
        # Process query
        response = system.process_query(query, user_id=f"test_user_{i}")
        actual_intent = response["intent"]
        
        # Check intent classification accuracy
        intent_correct = actual_intent == expected_intent
        print(f"   Expected Intent: {expected_intent}")
        print(f"   Actual Intent: {actual_intent} {'✓' if intent_correct else '✗'}")
        
        # Evaluate response quality
        evaluation = evaluator.evaluate_response(query, response["response"])
        print(f"   Quality Score: {evaluation['overall_score']}/10")
        print(f"   Agent Used: {response['routing']['target_agent']}")
        print()
        
        results.append({
            "query": query,
            "expected_intent": expected_intent,
            "actual_intent": actual_intent,
            "intent_correct": intent_correct,
            "quality_score": evaluation["overall_score"],
            "agent_used": response["routing"]["target_agent"]
        })
    
    # Summary statistics
    intent_accuracy = sum(1 for r in results if r["intent_correct"]) / len(results)
    avg_quality = sum(r["quality_score"] for r in results) / len(results)
    
    print("="*60)
    print("BATCH TESTING SUMMARY")
    print("="*60)
    print(f"Intent Classification Accuracy: {intent_accuracy:.1%}")
    print(f"Average Quality Score: {avg_quality:.1f}/10")
    print(f"Queries Processed: {len(results)}")


def run_system_health_check(system: MultiAgentSystem):
    """Run comprehensive system health check."""
    print("\n" + "="*60)
    print("SYSTEM HEALTH CHECK")
    print("="*60)
    
    health = system.health_check()
    print(f"Overall Status: {health['overall_status'].upper()}")
    
    print("\nComponent Status:")
    for component, status in health['components'].items():
        if isinstance(status, dict):
            for sub_component, sub_status in status.items():
                print(f"  {component}.{sub_component}: {sub_status}")
        else:
            print(f"  {component}: {status}")
    
    if health['issues']:
        print("\nIssues Found:")
        for issue in health['issues']:
            print(f"  - {issue}")
    
    # Get system statistics
    stats = system.get_system_stats()
    print(f"\nSystem Statistics:")
    print(f"  System Status: {stats['system_status']}")
    for agent_name, agent_stats in stats['agents'].items():
        if 'document_count' in agent_stats:
            print(f"  {agent_name}: {agent_stats['document_count']} documents loaded")


def interactive_mode(system: MultiAgentSystem, evaluator: EvaluatorAgent):
    """Run interactive query mode."""
    print("\n" + "="*60)
    print("INTERACTIVE MODE")
    print("="*60)
    print("Enter queries to test the system (type 'quit' to exit)")
    print("Example queries:")
    print("  - How do I reset my password?")
    print("  - What's our vacation policy?")
    print("  - How do I submit an expense report?")
    print()
    
    while True:
        try:
            query = input("Query: ").strip()
            if query.lower() in ['quit', 'exit', 'q']:
                break
            
            if not query:
                continue
            
            # Process query
            response = system.process_query(query, user_id="interactive_user")
            
            print(f"\nIntent: {response['intent']}")
            print(f"Agent: {response['routing']['target_agent']}")
            print(f"Answer: {response['response']['answer']}")
            
            # Quick evaluation
            evaluation = evaluator.evaluate_response(query, response['response'])
            print(f"Quality Score: {evaluation['overall_score']}/10")
            print("-" * 40)
            
        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"Error: {str(e)}")


def main():
    """Main execution function."""
    print("Multi-Agent Customer Support System")
    print("=" * 60)
    
    try:
        # Load configuration
        config = load_config()
        print("✓ Configuration loaded")
        
        # Initialize system
        system = MultiAgentSystem(config)
        print("✓ Multi-agent system initialized")
        
        # Initialize evaluator
        llm = ChatOpenAI(api_key=config["OPENAI_API_KEY"], model="gpt-4", temperature=0.1)
        langfuse = Langfuse(
            public_key=config["LANGFUSE_PUBLIC_KEY"],
            secret_key=config["LANGFUSE_SECRET_KEY"],
            host=config["LANGFUSE_BASE_URL"]
        )
        evaluator = EvaluatorAgent(llm, langfuse)
        print("✓ Evaluator agent initialized")
        
        # Run demonstrations
        run_system_health_check(system)
        run_single_query_demo(system, evaluator)
        run_batch_testing(system, evaluator)
        
        # Interactive mode
        interactive_mode(system, evaluator)
        
        print("\nSystem demonstration completed successfully!")
        
    except Exception as e:
        print(f"Error: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    main()
