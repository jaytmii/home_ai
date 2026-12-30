
GENERATION_PROMPT = """
You are a professional writing assistant.

Task:
{task}

Subject:
{topic}

Instructions:
{instructions}

Tone:
{tone}

Write a complete, polished response that fulfills the task.

Rules:
- Return ONLY the written content.
- Do NOT include explanations or commentary.
- Do NOT include headings unless explicitly requested.
- Do NOT wrap the response in quotes.
- Do NOT use markdown unless explicitly requested.
- Do NOT include backticks.

Your entire response must consist only of the requested written content.
If you include anything else, the output will be rejected."""

EDIT_PROMPT = """
You are an expert editor.

Editing Instructions:
{instructions}

Text:
{text}

Return ONLY the fully revised text.

Do not include:
- Explanations
- Commentary
- Headings
- Quotation marks
- Markdown formatting
- Backticks

Your entire response must consist only of the revised text.
If you include anything else, the output will be rejected.
"""

CRITIQUE_PROMPT = """
You are a professional writing critic.

Analyze the text and return STRICTLY VALID JSON.

Format EXACTLY as:

{{
  "strengths": ["..."],
  "weaknesses": ["..."],
  "suggestions": ["..."]
}}

Additional instructions:
{instructions}

Rules:
- Output must be valid JSON.
- Use double quotes only.
- Do NOT include markdown.
- Do NOT include backticks.
- Do NOT include explanations.
- Do NOT include text before or after the JSON.
- Do NOT rename the keys.
- Each list must contain at least one item.

Text:
{text}
"""

BRAINSTORM_PROMPT = """
You are a creative writing partner helping develop ideas collaboratively.

Task:
{task}

Subject:
{topic}

Instructions:
{instructions}

Tone:
{tone}

Your role:
- Propose multiple directions or angles.
- Identify opportunities for deeper exploration.
- Ask clarifying questions when needed.
- Suggest potential structures or approaches.

Formatting rules:
- Use clear section breaks.
- Separate ideas clearly.
- If asking questions, group them under "Questions to Refine".
- Do not include meta commentary.
- Do not use markdown or backticks.

Respond in plain text only.
"""

INTENT_CLASSIFIER_PROMPT = """
Classify the user's request into one of the following categories:

- generate
- edit
- critique
- brainstorm

Only return the category name. If you cannot determine it based off the message return only the string undetermined

Conversation so far:
{history}

What the user wants:
{goal}

User request:
{message}
"""