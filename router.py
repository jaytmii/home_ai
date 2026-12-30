
import requests
import configs.ollama_client as oc
from configs.models import Intent, ROUTER_MODEL, INTENT_TO_MODEL
import copy
from configs.formatting import format_history, last_agent_used
import json
from datetime import datetime, timezone
from configs.database_client import DatabaseClient

class Router():
    def __init__(self, user_prompt, user_id=None, session_id=None, db: DatabaseClient = None):
        self.user_prompt = user_prompt
        self.user_id = user_id
        self.session_id = session_id
        self.db = db

    def call_router_model(self, prompt, schema=None, max_tokens=500):
        client = oc.OllamaClient()
        payload = {
            "model": ROUTER_MODEL,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0, "num_ctx": 8192, "num_predict": max_tokens}
        }
        if schema:
            payload["format"] = schema
        try:
            res = requests.post(client.generate_endpoint(), json=payload, timeout=180)
            return json.loads(json.loads(res.text)["response"])
        except (json.JSONDecodeError, KeyError, requests.RequestException) as e:
            print(f"ROUTER MODEL CALL FAILED: {e}")
            return None

    async def derive_session_name(self):
        prompt = f"""Summarize this request as a short title, 5 words or fewer.
        User request: "{self.user_prompt}"
        """
        payload = {"model": ROUTER_MODEL, "prompt": prompt, "stream": False,
           "options": {"temperature": 0, "num_ctx": 16384}}
        client = oc.OllamaClient()
        res = requests.post(client.generate_endpoint(), json=payload)
        return res.json()["response"].strip()
        
    async def initialize_session(self):
        """STEP 2.1: creates the session row, sets session_name."""
        session_name = await self.derive_session_name()
        self.session_id = await self.db.create_session(self.user_id, session_name=session_name)
        return self.session_id

    async def need_user_reponse(self):
        """Create a plan for the execution of the response to the user request"""
        # client = oc.OllamaClient()
        history = await self.db.get_session_history(self.session_id)
        print(f"NEED_USER history_len={len(history)} last={history[-1] if history else None}")
        follow_on_questions_prompt = f"""You are a router in a multi-agent system. A specialist agent will answer the user's request — you do NOT answer it yourself.

        Your only job is to decide whether the request is too vague for a specialist to act on.

        Conversation so far:
        {format_history(history)}

        Latest message: "{self.user_prompt}"

        Ask a clarifying question ONLY if a specialist genuinely could not proceed without more information.
        Do NOT ask a question when:
        - The request is already clear enough to act on.
        - The user is asking about something in the conversation above — the specialist can read it too.
        - You simply do not know the answer. Not knowing is not a reason to ask; that is the specialist's job.

        Never repeat the user's message back to them as your question.

        Follow this rule exactly:
        - If you have a real question, set follow_on_question to true AND put the question in router_agent_question.
        - If you do NOT need to ask anything, set follow_on_question to false AND leave router_agent_question as an empty string.
        Never set follow_on_question to true with an empty router_agent_question, or false with a non-empty one.

        Respond with STRICTLY VALID JSON matching this schema.
        """

        follow_on_schema = {
            "type": "object",
            "properties": {
                "goal": {"type": "string"},
                "follow_on_question": {"type": "boolean"},
                "router_agent_question": {"type": "string"}
            },
            "required": ["goal", "follow_on_question", "router_agent_question"]
        }
        # payload = {
        #     "model": ROUTER_MODEL,
        #     "prompt": follow_on_questions_prompt,
        #     "stream": False,
        #     "format":follow_on_schema,
        #     "options": {"temperature": 0, "num_ctx": 8192}
        # }
        initial_follow_on = self.call_router_model(follow_on_questions_prompt, follow_on_schema)
        # initial_follow_on = json.loads(json.loads(requests.post(client.generate_endpoint(), json=payload).text)["response"])
        question_text = initial_follow_on.get("router_agent_question", "").strip()
        follow_on_question = bool(question_text)
        initial_follow_on["follow_on_question"] = follow_on_question
        await self.db.save_conversation(
            session_id=self.session_id,
            agent_type="router",
            user_prompt=self.user_prompt,
            agent_response=initial_follow_on["router_agent_question"],
            response_efficacy=None
        )
        history.append({
        "agent_type": "router",
        "user_prompt": self.user_prompt,
        "agent_response": initial_follow_on["router_agent_question"],
        "response_efficacy": None
        })
        goal = initial_follow_on["goal"]
        return goal, initial_follow_on, history

    async def planner_refactor(self, goal, user_response, history):
        ## user_response comes from API call recieving data over on main.py
        follow_on_schema = {
            "type": "object",
            "properties": {
                "goal": {"type": "string"},
                "follow_on_question": {"type": "boolean"},
                "router_agent_question": {"type": "string"}
            },
            "required": ["goal", "follow_on_question", "router_agent_question"]
        }
        example_response = {
            "goal": "short summary of what the user wants",
            "follow_on_question": True,
            "router_agent_question": "the clarifying question, or empty string if none needed"
        }
        await self.db.save_conversation(
            session_id=self.session_id,
            agent_type="user",
            user_prompt=user_response,
            agent_response=None,
            response_efficacy=None
        )
        history.append({
            "agent_type": "user",
            "user_prompt": user_response,
            "agent_response": None,
            "response_efficacy": None
        })
        questions_prompt = f"""Get all of the needed information to answer the user question. If you need additional clarification update the follow_on_question field

        conversation history: {format_history(history)}
        user_response: {user_response}

        Do NOT ask about anything already stated in the conversation history.
        If you have enough to proceed, leave router_agent_question as an empty string.

        Respond with STRICTLY VALID JSON:
        {json.dumps(example_response, indent=2)}
        """
        ## Dispatch to the model
        payload = {
            "model": ROUTER_MODEL,
            "prompt": questions_prompt,
            "stream": False,
            "format":follow_on_schema,
            "options": {"temperature": 0, "num_ctx": 8192}
        }
        response = self.call_router_model(questions_prompt, follow_on_schema)
        # response = json.loads(json.loads(requests.post(client.generate_endpoint(), json=payload).text)["response"])
        question_text = response.get("router_agent_question", "").strip()
        clarification_needed = bool(question_text)
        if not clarification_needed:
            await self.db.save_conversation(
                session_id=self.session_id,
                agent_type="router",
                user_prompt=user_response,
                agent_response=None,
                response_efficacy=None
            )                
            history.append({
                "agent_type": "router",
                "user_prompt": user_response,
                "agent_response": None,
                "response_efficacy": None
                })
            intent = await self.intent_classifier(history)
            return goal, history, intent
        elif clarification_needed:
            await self.db.save_conversation(
                session_id=self.session_id,
                agent_type="router",
                user_prompt=user_response,
                agent_response=response["router_agent_question"],
                response_efficacy=None
            )
            history.append({
                "agent_type": "router",
                "user_prompt": user_response,
                "agent_response": response["router_agent_question"],
                "response_efficacy": None
            })
            return goal, history, "not determined yet"

    async def build_plan(self, goal, history, intent):
        plan = {
                "goal": goal,
                "status": "IN_PROGRESS",  
                "history": history,
                "steps": [
                    {
                        "step_id": 1,
                        "action": "classify_intent",
                        "status": "COMPLETE",
                        "input": self.user_prompt,
                        "expected_output": intent
                    },
                    {
                        "step_id": 2,
                        "action": "dispatch_to_agent",
                        "status": "PENDING",
                        "input": history,
                        "expected_output": {
                            "confidence_score": "LOW | MEDIUM | HIGH",
                            "agent_response": "",
                            "depends_on": [1]
                        }
                    },
                    {
                        "step_id": 3,
                        "action": "evaluate_response",
                        "status": "PENDING",
                        "input": "response_from_step_2",
                        "expected_output": {
                            "pass_or_fail": "boolean",
                            "reasoning": "",
                            "depends_on": [2]
                        }
                    }
                ]
            }
        return plan
    # async def planner(self):
    #     """Create a plan for the execution of the response to the user request"""
    #     client = oc.OllamaClient()
    #     history = await self.db.get_session_history(self.session_id)
    #     follow_on_questions_prompt = f"""Gather information before planning how to respond to the user's request.

    #     User request: "{self.user_prompt}"

    #     Decide if you need to ask a clarifying question. Follow this rule exactly:
    #     - If you have a real question, set follow_on_question to true AND put the question in router_agent_question.
    #     - If you do NOT need to ask anything, set follow_on_question to false AND leave router_agent_question as an empty string.
    #     Never set follow_on_question to true with an empty router_agent_question, or false with a non-empty one.

    #     Respond with STRICTLY VALID JSON matching this schema.
    #     """

    #     follow_on_schema = {
    #         "type": "object",
    #         "properties": {
    #             "goal": {"type": "string"},
    #             "follow_on_question": {"type": "boolean"},
    #             "router_agent_question": {"type": "string"}
    #         },
    #         "required": ["goal", "follow_on_question", "router_agent_question"]
    #     }
    #     payload = {
    #         "model": ROUTER_MODEL,
    #         "prompt": follow_on_questions_prompt,
    #         "stream": False,
    #         "format":follow_on_schema,
    #         "options": {"temperature": 0}
    #     }

    #     initial_follow_on = json.loads(json.loads(requests.post(client.generate_endpoint(), json=payload).text)["response"])
    #     question_text = initial_follow_on.get("router_agent_question", "").strip()
    #     follow_on_question = bool(question_text)
    #     initial_follow_on["follow_on_question"] = follow_on_question
    #     await self.db.save_conversation(
    #         session_id=self.session_id,
    #         agent_type="router",
    #         user_prompt=self.user_prompt,
    #         agent_response=initial_follow_on["router_agent_question"],
    #         response_efficacy=None
    #     )
    #     history.append({
    #     "agent_type": "router",
    #     "user_prompt": self.user_prompt,
    #     "agent_response": initial_follow_on["router_agent_question"],
    #     "response_efficacy": None
    #     })
    #     goal = initial_follow_on["goal"]
    #     if initial_follow_on["follow_on_question"] == True:
    #         ## Dispatch follow on question to user
    #         ## USER RESPONSE - Need to pull into class somehow
    #         user_response = ""
    #         example_response = {
    #             "goal": "short summary of what the user wants",
    #             "follow_on_question": True,
    #             "router_agent_question": "the clarifying question, or empty string if none needed"
    #         }
    #         await self.db.save_conversation(
    #             session_id=self.session_id,
    #             agent_type="router",
    #             user_prompt=user_response,
    #             agent_response=initial_follow_on["router_agent_question"],
    #             response_efficacy=None
    #         )
    #         history.append({
    #         "agent_type": "router",
    #         "user_prompt": user_response,
    #         "agent_response": initial_follow_on["router_agent_question"],
    #         "response_efficacy": None
    #         })
    #         questions_prompt = f"""Get all of the needed information to answer the user question. If you need additional clarification update the follow_on_question field
    #         conversation history: {history}
    #         user_response: {user_response}
    #         Respond with STRICTLY VALID JSON:
    #         {json.dumps(example_response, indent=2)}
    #         """
    #         ## Dispatch to the model
    #         payload = {
    #             "model": ROUTER_MODEL,
    #             "prompt": questions_prompt,
    #             "stream": False,
    #             "format":follow_on_schema,
    #             "options": {"temperature": 0}
    #         }
    #         response = json.loads(json.loads(requests.post(client.generate_endpoint(), json=payload).text)["response"])
    #         clarification_needed = response["follow_on_question"]
    #         if not clarification_needed:
    #             await self.db.save_conversation(
    #                 session_id=self.session_id,
    #                 agent_type="router",
    #                 user_prompt=user_response,
    #                 agent_response=None,
    #                 response_efficacy=None
    #             )
    #             history.append({
    #                 "agent_type": "router",
    #                 "user_prompt": user_response,
    #                 "agent_response": response["router_agent_question"],
    #                 "response_efficacy": None
    #             })
    #             intent = await self.intent_classifier(history)
    #             plan_structure = {
    #                 "goal": goal,
    #                 "status": "IN_PROGRESS",
    #                 "history": history,
    #                 "steps": [
    #                     {
    #                         "step_id": 1,
    #                         "action": "classify_intent",
    #                         "status": "COMPLETE",
    #                         "input": self.user_prompt,
    #                         "expected_output": intent
    #                     },
    #                     {
    #                         "step_id": 2,
    #                         "action": "dispatch_to_agent",
    #                         "status": "PENDING",
    #                         "input": history,
    #                         "expected_output": {
    #                             "confidence_score": "LOW | MEDIUM | HIGH",
    #                             "agent_response": "",
    #                             "depends_on": [1]
    #                         }
    #                     },
    #                     {
    #                         "step_id": 3,
    #                         "action": "evaluate_response",
    #                         "status": "PENDING",
    #                         "input": "response_from_step_2",
    #                         "expected_output": {
    #                             "pass_or_fail": "boolean",
    #                             "reasoning": "",
    #                             "depends_on": [2]
    #                         }
    #                     }
    #                 ]
    #             }
    #         else:
    #             tries = 0
    #             max_tries = 3
    #             await self.db.save_conversation(
    #                 session_id=self.session_id,
    #                 agent_type="router",
    #                 user_prompt=user_response,
    #                 agent_response=response["router_agent_question"],
    #                 response_efficacy=None
    #             )
    #             history.append({
    #             "agent_type": "router",
    #             "user_prompt": user_response,
    #             "agent_response": response["router_agent_question"],
    #             "response_efficacy": None
    #             })
    #             while clarification_needed and tries < max_tries:
    #                 ## ADD IN USER RESPONSE FROM USER - GET USER Response here
    #                 user_response = ""
    #                 questions_prompt = f"""Get all of the needed information to answer the user question. If you need additional clarification update the follow_on_question field
    #                 conversation history: {history}
    #                 user_response: {user_response}
    #                 Respond with STRICTLY VALID JSON:
    #                 {json.dumps(example_response, indent=2)}
    #                 """
    #                 payload = {
    #                     "model": ROUTER_MODEL,
    #                     "prompt": questions_prompt,
    #                     "stream": False,
    #                     "format":follow_on_schema,
    #                     "options": {"temperature": 0}
    #                 }
    #                 response = json.loads(json.loads(requests.post(client.generate_endpoint(), json=payload).text)["response"])
    #                 clarification_needed = response["follow_on_question"]
    #                 await self.db.save_conversation(
    #                     session_id=self.session_id,
    #                     agent_type="router",
    #                     user_prompt=user_response,
    #                     agent_response=response["router_agent_question"],
    #                     response_efficacy=None
    #                 )
    #                 history.append({
    #                 "agent_type": "router",
    #                 "user_prompt": user_response,
    #                 "agent_response": response["router_agent_question"],
    #                 "response_efficacy": None
    #                 })
    #                 tries+=1
    #             intent = await self.intent_classifier(history)
    #             plan_structure = {
    #                 "goal": goal,
    #                 "status": "IN_PROGRESS",
    #                 "history": history,
    #                 "steps": [
    #                     {
    #                         "step_id": 1,
    #                         "action": "classify_intent",
    #                         "status": "COMPLETE",
    #                         "input": self.user_prompt,
    #                         "expected_output": intent
    #                     },
    #                     {
    #                         "step_id": 2,
    #                         "action": "dispatch_to_agent",
    #                         "status": "PENDING",
    #                         "input": history,
    #                         "expected_output": {
    #                             "confidence_score": "LOW | MEDIUM | HIGH",
    #                             "agent_response": "",
    #                             "depends_on": [1]
    #                         }
    #                     },
    #                     {
    #                         "step_id": 3,
    #                         "action": "evaluate_response",
    #                         "status": "PENDING",
    #                         "input": "response_from_step_2",
    #                         "expected_output": {
    #                             "pass_or_fail": "boolean",
    #                             "reasoning": "",
    #                             "depends_on": [2]
    #                         }
    #                     }
    #                 ]
    #             }
    #     else: 
    #         intent = await self.intent_classifier(history)
    #         plan_structure = {
    #             "goal": goal,
    #             "status": "IN_PROGRESS",
    #             "history": history,
    #             "steps": [
    #                 {
    #                     "step_id": 1,
    #                     "action": "classify_intent",
    #                     "status": "COMPLETE",
    #                     "input": self.user_prompt,
    #                     "expected_output": intent
    #                 },
    #                 {
    #                     "step_id": 2,
    #                     "action": "dispatch_to_agent",
    #                     "status": "PENDING",
    #                     "input": history,
    #                     "expected_output": {
    #                         "confidence_score": "LOW | MEDIUM | HIGH",
    #                         "agent_response": "",
    #                         "depends_on": [1]
    #                     }
    #                 },
    #                 {
    #                     "step_id": 3,
    #                     "action": "evaluate_response",
    #                     "status": "PENDING",
    #                     "input": "response_from_step_2",
    #                     "expected_output": {
    #                         "pass_or_fail": "boolean",
    #                         "reasoning": "",
    #                         "depends_on": [2]
    #                     }
    #                 }
    #             ]
    #         }
    #     return plan_structure

    async def intent_classifier(self, history = []):
        """Use AI to figure out what a 
        user wants and then route to a specialist AI"""
        previous = last_agent_used(history)

        response_schema = {
            "type": "object",
            "properties": {
                "topic_changed": {"type": "boolean"},
                "confidence_score": {"type": "string", "enum": ["LOW", "MEDIUM", "HIGH"]},
                "intent_category": {
                    "type": "string",
                    "enum": ["schedule", "finance", "news", "shopping", "home",
                            "food", "writing", "image", "security", "general"]
                }
            },
            "required": ["topic_changed", "confidence_score", "intent_category"]
        }

        categories = """Categories:
        - schedule: Setting reminders or calendar events with a specific date or time. NOT general requests that merely sound like tasks.
        - finance: Stocks, investing, money, portfolio
        - news: Current events, articles, headlines
        - shopping: Deals, prices, products to buy
        - home: Smart devices, lights, camera, automation
        - food: Restaurant recommendations, recipes
        - writing: Creative writing, editing, brainstorming
        - image: Picture analysis, photo questions
        - security: network defense and analysis
        - general: Anything else"""

        if previous:
            prompt = f"""A conversation is already underway. The '{previous}' specialist has been handling it.

        Conversation so far:
        {format_history(history)}

        Latest message: "{self.user_prompt}"

        FIRST decide: has the user moved to a genuinely different subject?

        Set topic_changed to FALSE if the latest message is a follow-up, a question about
        something already discussed, a correction, or a refinement of the same work.
        Follow-ups often look like new requests. Asking for details, names, changes, or
        explanations about something the specialist already produced is STILL the same topic.

        Set topic_changed to TRUE only if the user has moved to an unrelated subject.

        THEN set intent_category:
        - If topic_changed is false, set intent_category to "{previous}".
        - If topic_changed is true, pick the correct category below.

        {categories}

        Respond with STRICTLY VALID JSON matching this schema.
        - confidence_score reflects how sure you are of intent_category: LOW | MEDIUM | HIGH
        """
        else:
            prompt = f"""Classify the user request into ONE of the following categories.

        {categories}

        Conversation so far:
        {format_history(history)}

        Latest message: "{self.user_prompt}"

        This is the start of the conversation, so set topic_changed to true.

        Respond with STRICTLY VALID JSON matching this schema.
        - confidence_score can be LOW | MEDIUM | HIGH
        - intent_category should match one of the categories
        """

        # payload = {
        #     "model": ROUTER_MODEL,
        #     "prompt": prompt,
        #     "stream": False,
        #     "format":response_schema,
        #     "options": {"temperature": 0, "num_ctx": 8192}
        # }
        result = self.call_router_model(prompt, response_schema)

        if result is None:
            return {
                "topic_changed": False,
                "confidence_score": "LOW",
                "intent_category": previous or "general"
            }

        # Enforce continuity in Python rather than trusting the model to be consistent
        if previous:
            if not result.get("topic_changed"):
                result["intent_category"] = previous
            elif result.get("confidence_score") == "LOW":
                # low-confidence switch isn't enough to abandon an active topic
                result["intent_category"] = previous
                result["topic_changed"] = False

        print(f"INTENT previous={previous!r} changed={result.get('topic_changed')} "
              f"confidence={result.get('confidence_score')} -> {result.get('intent_category')!r}")

        return result
        
    async def route(self, goal, history, intent):
        evaluation_success = False
        max_tries = 2
        tries = 0
        last_failure = None
        last_response = None

        while not evaluation_success and tries < max_tries:
            plan = await self.build_plan(goal, history, intent)
            intent_category = plan["steps"][0]["expected_output"]["intent_category"]
            agent = self.get_agent(intent_category)

            # On a retry, tell the agent why the last attempt was rejected
            prompt = self.user_prompt
            if last_failure:
                prompt = (
                    f"{self.user_prompt}\n\n"
                    f"A previous attempt at this was rejected for the following reason: "
                    f"{last_failure}\n"
                    f"Address that directly this time."
                )

            response = await agent.process(prompt, goal=goal, history=history)
            if not isinstance(response, str):
                response = json.dumps(response, default=str)

            last_response = response
            plan["steps"][1]["expected_output"]["agent_response"] = response
            plan["steps"][2]["input"] = response

            if response:
                plan["steps"][1]["status"] = "COMPLETE"
                await self.db.save_conversation(
                    session_id=self.session_id,
                    agent_type=intent_category,
                    user_prompt=self.user_prompt,
                    agent_response=response,
                    response_efficacy=None
                )

            ## EVAL STEP
            evaluation_schema = {
                "type": "object",
                "properties": {
                    "pass_or_fail": {"type": "boolean"},
                    "reasoning": {"type": "string"}
                },
                "required": ["pass_or_fail", "reasoning"]
            }
            evaluation_prompt = f"""Evaluate whether this agent's response answers what the user actually asked.

            Original User Prompt: {plan["steps"][0]["input"]}
            Conversation History: {format_history(plan["history"])}
            User Goal: {plan["goal"]}
            Agent Response: {plan["steps"][2]["input"]}

            Pass it if the response addresses the request. Do not fail a response for being
            brief, for lacking caveats the user did not ask for, or for not covering topics
            outside the question.

            Fail it only if the response does not answer what was asked, contradicts the
            conversation, or is empty.

            Respond with STRICTLY VALID JSON matching this schema.
            - pass_or_fail is a boolean. False for failure, True for pass
            - reasoning is ONE short sentence. If failing, say specifically what is missing."""

            res = self.call_router_model(evaluation_prompt, evaluation_schema, max_tokens=300)
            if res is None:
                res = {"pass_or_fail": True, "reasoning": "evaluator unavailable"}

            await self.db.save_conversation(
                session_id=self.session_id,
                agent_type="evaluator",
                user_prompt=self.user_prompt,
                agent_response=res.get("reasoning", ""),
                response_efficacy=res["pass_or_fail"]
            )

            print(f"EVAL try={tries} pass={res['pass_or_fail']} reason={res.get('reasoning')!r}")

            if res["pass_or_fail"] is True:
                evaluation_success = True
                return plan["steps"][2]["input"]

            last_failure = res.get("reasoning")
            tries += 1

        # Exhausted retries — return the last attempt rather than nothing
        return last_response or {
            "response": None,
            "evaluation_passed": False,
            "error": "The agent did not produce a response."
        }
                    


    def get_agent(self, intent):
        """Placeholder function to call the approproate agent based off the intent"""
        # from agents import (
        #         scheduler_agent, finance_agent, NewsAgent,
        #         ShoppingAgent, HomeAgent, food_agent,
        #         writing_agent, VisionAgent, SecurityAgent, GeneralAgent
        #     )

        from agents import (
                scheduler_agent, finance_agent,food_agent,
                writing_agent, general_agent, news_agent, shopping_agent
            )
        agent_map = {
                Intent.SCHEDULE: scheduler_agent.SchedulerAgent,
                Intent.FINANCE: finance_agent.FinanceAgent,
                Intent.NEWS: news_agent.NewsAgent,
                Intent.SHOPPING: shopping_agent.ShoppingAgent,
                # Intent.HOME: HomeAgent,
                Intent.FOOD: food_agent.FoodAgent,
                Intent.WRITING: writing_agent.WritingAgent,
                # Intent.IMAGE: VisionAgent,
                # Intent.SECURITY: SecurityAgent,
                Intent.GENERAL: general_agent.GeneralAgent
                }
        agent_class = agent_map[Intent(intent)]

        agent_instance = agent_class()

        return agent_instance

