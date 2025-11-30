"""
Evaluator Agent for Response Quality Assessment

This module implements an automated evaluator that scores response quality
and integrates with Langfuse for continuous monitoring.
"""

from typing import Dict, Any, List
from langchain_openai import ChatOpenAI
from langchain.prompts import ChatPromptTemplate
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

logger = logging.getLogger(__name__)


class EvaluatorAgent:
    """
    Automated evaluator for assessing response quality across multiple dimensions.
    
    Evaluates responses on relevance, completeness, accuracy, and helpfulness
    to ensure high-quality customer support interactions.
    """
    
    def __init__(self, llm: ChatOpenAI, langfuse: Langfuse):
        self.llm = llm
        self.langfuse = langfuse
        self.evaluation_prompt = self._create_evaluation_prompt()
    
    def _create_evaluation_prompt(self) -> ChatPromptTemplate:
        """Create the evaluation prompt template."""
        system_message = """You are an expert evaluator for customer support responses. 
        Evaluate the quality of responses across multiple dimensions and provide scores.
        
        Evaluation Criteria:
        1. RELEVANCE (1-10): How well does the response address the specific question?
        2. COMPLETENESS (1-10): Does the response provide comprehensive information?
        3. ACCURACY (1-10): Is the information factually correct and policy-compliant?
        4. HELPFULNESS (1-10): How actionable and useful is the response?
        5. CLARITY (1-10): Is the response clear, well-structured, and easy to understand?
        
        Scoring Guidelines:
        - 9-10: Excellent - Exceeds expectations
        - 7-8: Good - Meets expectations well
        - 5-6: Adequate - Meets basic requirements
        - 3-4: Poor - Below expectations
        - 1-2: Very Poor - Fails to meet requirements
        
        Provide scores and brief justification for each dimension.
        Calculate an overall score as the average of all dimensions.
        
        Original Query: {query}
        Agent Response: {response}
        Domain: {domain}
        """
        
        human_message = """Please evaluate this response and provide:
        1. Individual scores (1-10) for each dimension
        2. Brief justification for each score
        3. Overall score (average)
        4. Key strengths and areas for improvement
        
        Format your response as JSON with the following structure:
        {{
            "relevance": {{"score": X, "justification": "..."}},
            "completeness": {{"score": X, "justification": "..."}},
            "accuracy": {{"score": X, "justification": "..."}},
            "helpfulness": {{"score": X, "justification": "..."}},
            "clarity": {{"score": X, "justification": "..."}},
            "overall_score": X.X,
            "strengths": ["...", "..."],
            "improvements": ["...", "..."]
        }}"""
        
        return ChatPromptTemplate.from_messages([
            ("system", system_message),
            ("human", human_message)
        ])
    
    @observe(name="evaluator_assess_response")
    def evaluate_response(self, query: str, response: Dict[str, Any], trace_id: str = None) -> Dict[str, Any]:
        """
        Evaluate a response and submit scores to Langfuse.
        
        Args:
            query: Original user query
            response: Agent response to evaluate
            trace_id: Langfuse trace ID for linking evaluation
            
        Returns:
            Evaluation results with scores and feedback
        """
        try:
            # Extract response content
            answer = response.get("answer", "")
            domain = response.get("domain", "Unknown")
            
            # Format evaluation prompt
            messages = self.evaluation_prompt.format_messages(
                query=query,
                response=answer,
                domain=domain
            )
            
            # Get evaluation from LLM
            evaluation_response = self.llm.invoke(messages)
            
            # Parse evaluation (simplified - in production, use proper JSON parsing)
            evaluation_text = evaluation_response.content
            
            # Create structured evaluation result
            evaluation_result = self._parse_evaluation(evaluation_text, query, response)
            
            # Submit scores to Langfuse
            if trace_id:
                self._submit_to_langfuse(evaluation_result, trace_id)
            
            logger.info(f"Evaluated response with overall score: {evaluation_result.get('overall_score', 'N/A')}")
            return evaluation_result
            
        except Exception as e:
            logger.error(f"Error in response evaluation: {str(e)}")
            return self._create_fallback_evaluation(query, response, str(e))
    
    def _parse_evaluation(self, evaluation_text: str, query: str, response: Dict[str, Any]) -> Dict[str, Any]:
        """Parse evaluation response into structured format."""
        try:
            # Simplified parsing - extract key information
            # In production, use proper JSON parsing with error handling
            
            # Extract scores using simple text parsing
            lines = evaluation_text.split('\n')
            scores = {}
            overall_score = 7.0  # Default fallback
            
            # Look for score patterns
            for line in lines:
                if 'relevance' in line.lower() and 'score' in line.lower():
                    scores['relevance'] = self._extract_score(line)
                elif 'completeness' in line.lower() and 'score' in line.lower():
                    scores['completeness'] = self._extract_score(line)
                elif 'accuracy' in line.lower() and 'score' in line.lower():
                    scores['accuracy'] = self._extract_score(line)
                elif 'helpfulness' in line.lower() and 'score' in line.lower():
                    scores['helpfulness'] = self._extract_score(line)
                elif 'clarity' in line.lower() and 'score' in line.lower():
                    scores['clarity'] = self._extract_score(line)
                elif 'overall' in line.lower() and 'score' in line.lower():
                    overall_score = self._extract_score(line)
            
            # Calculate overall score if not found
            if scores and overall_score == 7.0:
                overall_score = sum(scores.values()) / len(scores)
            
            return {
                "evaluation_id": f"eval_{hash(query + str(response))}"[:16],
                "query": query,
                "domain": response.get("domain", "Unknown"),
                "scores": scores,
                "overall_score": round(overall_score, 1),
                "evaluation_text": evaluation_text,
                "metadata": {
                    "response_length": len(response.get("answer", "")),
                    "num_sources": response.get("num_sources", 0),
                    "confidence": response.get("confidence", "unknown")
                }
            }
            
        except Exception as e:
            logger.error(f"Error parsing evaluation: {str(e)}")
            return self._create_fallback_evaluation(query, response, str(e))
    
    def _extract_score(self, text: str) -> float:
        """Extract numeric score from text line."""
        try:
            # Look for numbers in the text
            import re
            numbers = re.findall(r'\d+\.?\d*', text)
            if numbers:
                score = float(numbers[0])
                return min(max(score, 1.0), 10.0)  # Clamp between 1-10
            return 7.0  # Default fallback
        except:
            return 7.0
    
    def _submit_to_langfuse(self, evaluation: Dict[str, Any], trace_id: str):
        """Submit evaluation scores to Langfuse."""
        try:
            # Submit overall score
            self.langfuse.score(
                trace_id=trace_id,
                name="overall_quality",
                value=evaluation["overall_score"],
                comment=f"Automated evaluation - Overall: {evaluation['overall_score']}/10"
            )
            
            # Submit individual dimension scores
            for dimension, score in evaluation.get("scores", {}).items():
                self.langfuse.score(
                    trace_id=trace_id,
                    name=f"quality_{dimension}",
                    value=score,
                    comment=f"{dimension.title()} evaluation score"
                )
            
            logger.info(f"Submitted evaluation scores to Langfuse for trace {trace_id}")
            
        except Exception as e:
            logger.error(f"Error submitting to Langfuse: {str(e)}")
    
    def _create_fallback_evaluation(self, query: str, response: Dict[str, Any], error: str) -> Dict[str, Any]:
        """Create fallback evaluation when parsing fails."""
        return {
            "evaluation_id": f"fallback_{hash(query)}"[:16],
            "query": query,
            "domain": response.get("domain", "Unknown"),
            "scores": {
                "relevance": 5.0,
                "completeness": 5.0,
                "accuracy": 5.0,
                "helpfulness": 5.0,
                "clarity": 5.0
            },
            "overall_score": 5.0,
            "evaluation_text": f"Evaluation failed: {error}",
            "metadata": {
                "response_length": len(response.get("answer", "")),
                "num_sources": response.get("num_sources", 0),
                "confidence": response.get("confidence", "unknown"),
                "evaluation_error": error
            }
        }
    
    def batch_evaluate(self, evaluations: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Evaluate multiple responses in batch."""
        results = []
        for item in evaluations:
            try:
                result = self.evaluate_response(
                    item["query"],
                    item["response"],
                    item.get("trace_id")
                )
                results.append(result)
            except Exception as e:
                logger.error(f"Error in batch evaluation: {str(e)}")
                results.append(self._create_fallback_evaluation(
                    item["query"],
                    item["response"],
                    str(e)
                ))
        
        return results
