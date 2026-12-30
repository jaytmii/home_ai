"""
Docstring for agents.finance_agent
"""
import json
import re
from datetime import datetime, timedelta
from configs.ollama_client import OllamaClient
from tools.tool_schemas import WEB_SEARCH, GET_CURRENT_TIME, GET_STOCK_PRICE, FETCH_URL, GET_MARKET_MOVERS, MOVERS_WITH_CONTEXT, GET_MOMENTUM
from configs.models import Intent, INTENT_TO_MODEL
from .base_agent import BaseAgent
from .finance import finance_prompts as fp
from configs.formatting import format_history

class FinanceAgent(BaseAgent):
    """
    Agent for financial analysis and investment advice.
    
    Handles requests like:
    - "Should I invest in tech stocks?"
    - "Analyze my portfolio allocation"
    - "What are the risks of cryptocurrency?"
    - "Should I rebalance my investments?"
    
    Uses wizardlm2:7b-q4_K_M for detailed financial reasoning.
    
    DISCLAIMER: This provides educational information only.
    Not financial advice. Consult a licensed advisor for investment decisions.
    """

    TOOLS = [WEB_SEARCH, GET_CURRENT_TIME, GET_STOCK_PRICE, FETCH_URL, GET_MARKET_MOVERS, MOVERS_WITH_CONTEXT, GET_MOMENTUM]

    def __init__(self):
        model = INTENT_TO_MODEL[Intent.FINANCE]
        super().__init__(model)

    
    async def process(self, message, goal=None, history=None):
        """
        Process a financial analysis request.

        Steps:
        1. Determine the type of financial question
        2. Extract relevant financial context (portfolio, goals, risk tolerance)
        3. Generate analysis using LLM
        4. Format response with clear reasoning
        5. Add disclaimer
        
        Args:
            message: User's financial question
            
        Returns:
            Financial analysis with reasoning and disclaimer
            
        Example:
            >>> agent = FinanceAgent(model="wizardlm2:7b-q4_K_M")
            >>> response = await agent.process("Should I rebalance my portfolio?")
            >>> print(response)
        """

        question_type = await self.classify_question_type(message)
        context = await self.extract_financial_context(message, goal, history)
        analysis = await self.generate_analysis(message, question_type, context)
        return await self.format_response(analysis)
    
    async def classify_question_type(self, message:str) -> str:
        """Determine what type of question is being asked in the user message and then classify it
        
        Args:
            message: User's question
            
        Returns:
            Question type category
            
        Types:
        - portfolio_analysis: Analyzing existing investments
        - investment_decision: Should I buy/sell X?
        - risk_assessment: What are the risks?
        - strategy_advice: General investment strategy
        - concept_explanation: What is X? How does Y work?
        """
        prompt = f"""Classify this user message question into one category: {message}
        Categories:
        - market_data: Asking for current prices, today's movement, performance numbers, or which stocks moved. Wants data, not analysis.
        - portfolio_analysis: Questions about existing portfolio allocation or rebalancing
        - investment_decision: Should I buy/sell/invest in something specific?
        - risk_assessment: Questions about risks or volatility
        - strategy_advice: General investment strategy or long-term planning
        - concept_explanation: Explaining financial concepts or terms

        Return ONLY the category name, nothing else.
        """

        response = await self.generate(prompt, max_tokens=50)
        return response.strip().lower()
    
    
    async def extract_financial_context(self, message, goal=None, history=None):
        """Use an LLM call to determine the question type based off user message.
        
        Args:
            message: User's question
            
        Returns:
            dictionary with extracted context
            
        Extracts:
        - Portfolio
        - Investment Timeline
        - Risk Tolerance
        - Goals
        - Current market conditions mentioned"""
        history = format_history(history)
        prompt = f"""Extract the financial context from the following message: "{message}"

        Conversation so far: {history}
        What the user wants: {goal}

        Identify if the user mentions the following
        - Current portfolio allocation (e.g., "70% stocks, 30% bonds")
        - Investment timeline (e.g., "long-term", "10 years", "retirement")
        - Risk tolerance (e.g., "moderate", "conservative", "aggressive")
        - Financial goals (e.g., "growth", "income", "preserve capital")
        - Amount to invest (if mentioned)
        
        Summarize in 2 to 3 sentences"""

        response = await self.generate(prompt, max_tokens =2000)

        return {
            "raw_context": response.strip(),
            "original_question":message
        }
    
    async def generate_analysis(self, message:str, question_type:str, context:dict) -> str:
        """
        Generate financial analysis based on the question type and context
            Args:
                message: user message
                question_type: type of question
                context: Extract of the original question and financial context
                
            Returns:
                Detailed analysis with reasoning
        """
        ## Get question type to use for directing the premade prompts
        if question_type == "market_data":
            analysis_prompt = fp.BUILD_MARKET_DATA_PROMPT.format(message=message, context=context["raw_context"])
        elif question_type == "portfolio_analysis":
            analysis_prompt = fp.BUILD_PORTFOLIO_PROMPT.format(message=message, context=context["raw_context"])
        elif question_type == "investment_decision":
            analysis_prompt = fp.BUILD_DECISION_PROMPT.format(message=message, context=context["raw_context"])
        elif question_type == "risk_assessment":
            analysis_prompt = fp.BUILD_RISK_PROMPT.format(message=message, context=context["raw_context"])
        elif question_type == "concept_explanation":
            analysis_prompt = fp.BUILD_EXPLANATION_PROMPT.format(message=message, context=context["raw_context"])
        else:
            analysis_prompt = fp.BUILD_STRATEGY_PROMPT.format(message=message, context=context["raw_context"])

        return await self.generate_with_tools(
            analysis_prompt,
            tools=self.TOOLS,
            max_tokens=800
        )
    
    async def format_response(self, analysis: str) -> str:
        """
        Format the analysis with structure and disclaimer.
        
        Args:
            analysis: Raw analysis from LLM
            
        Returns:
            Formatted response with header and disclaimer
        """
        analysis = analysis.strip()

        formatted = "FINANCIAL ANALYSIS\n\n"
        formatted += analysis
        formatted += "\n\n"

        formatted += "DISCLAIMER: This is an LLM, and this is education only. Investment carries risks!"

        return formatted
    

    # Helper methods for specific use cases
    
    async def analyze_portfolio(
        self, 
        allocation: str, 
        risk_tolerance: str = "moderate",
        timeline: str = "long-term"
    ) -> str:
        """
        Analyze a specific portfolio allocation.
        
        Args:
            allocation: Portfolio breakdown (e.g., "70% stocks, 30% bonds")
            risk_tolerance: Risk tolerance level
            timeline: Investment timeline
            
        Returns:
            Portfolio analysis
            
        Example:
            >>> response = await agent.analyze_portfolio(
            ...     allocation="60% stocks, 40% bonds",
            ...     risk_tolerance="conservative",
            ...     timeline="10 years"
            ... )
        """
        message = f"Analyze this portfolio allocation: {allocation}. "
        message += f"Risk tolerance: {risk_tolerance}. "
        message += f"Timeline: {timeline}. Should I rebalance?"
        
        return await self.process(message)
    
    
    async def assess_investment(
        self, 
        investment_type: str,
        amount: str = None,
        context: str = None
    ) -> str:
        """
        Assess a potential investment.
        
        Args:
            investment_type: What to invest in (e.g., "tech stocks", "real estate")
            amount: Optional amount to invest
            context: Optional additional context
            
        Returns:
            Investment assessment
            
        Example:
            >>> response = await agent.assess_investment(
            ...     investment_type="cryptocurrency",
            ...     amount="$5000",
            ...     context="I'm 35 years old with moderate risk tolerance"
            ... )
        """
        message = f"Should I invest in {investment_type}?"
        if amount:
            message += f" Amount: {amount}."
        if context:
            message += f" Context: {context}"
        
        return await self.process(message)
             
            
