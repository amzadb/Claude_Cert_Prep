from dotenv import load_dotenv
load_dotenv() #  Loads ANTHROPIC_API_KEY from .env file

import json
import anthropic

# Initialize the Anthropic client
client = anthropic.Anthropic()

# 1. Define your local tool functions
def get_stock_price(ticker: str) -> str:
    """Mock local function to fetch stock data."""
    prices = {"GOOG": "175.45", "AAPL": "220.10", "MSFT": "415.30"}
    price = prices.get(ticker.upper(), "Unknown")
    return json.dumps({"ticker": ticker.upper(), "price": price, "currency": "USD"})

# Map tool names to actual Python functions
available_tools = {
    "get_stock_price": get_stock_price
}

# 2. Define the tool schema to pass to Claude
tools = [
    {
        "name": "get_stock_price",
        "description": "Get the current stock price for a given ticker symbol.",
        "input_schema": {
            "type": "object",
            "properties": {
                "ticker": {
                    "type": "string",
                    "description": "The stock ticker symbol, e.g. GOOG, AAPL"
                }
            },
            "required": ["ticker"]
        }
    }
]

# 3. Initialize conversation history
messages = [
    {
        "role": "user",
        "content": "Can you check the current stock price of GOOG and calculate its value for 50 shares?"
    }
]

print(f"User: {messages[0]['content']}\n" + "-" * 50)

# 4. The Agentic Loop
while True:
    # Send request to Claude API with tools and conversation history
    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1024,
        tools=tools,
        messages=messages
    )
    
    print(f"API Stop Reason: {response.stop_reason}")

    # Case A: Claude wants to invoke one or more tools
    if response.stop_reason == "tool_use":
        # Step 1: Append Claude's response (containing the tool_use blocks) to history
        messages.append({"role": "assistant", "content": response.content})
        
        tool_results = []
        
        # Step 2: Iterate through blocks to find and execute local tool calls
        for content_block in response.content:
            if content_block.type == "tool_use":
                tool_use_id = content_block.id
                tool_name = content_block.name
                tool_input = content_block.input
                
                print(f"  ⚡ [Local Execution] Running '{tool_name}' with ID: {tool_use_id}")
                print(f"     Input arguments: {tool_input}")
                
                # Execute the local Python function safely
                if tool_name in available_tools:
                    tool_output = available_tools[tool_name](**tool_input)
                else:
                    tool_output = json.dumps({"error": f"Tool {tool_name} not found"})
                
                print(f"     Tool output: {tool_output}")
                
                # Step 3: Package the result with the matching tool_use_id
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": tool_use_id,
                    "content": tool_output
                })
        
        # Step 4: Append the tool results back as a user message to complete the turn
        messages.append({"role": "user", "content": tool_results})
        
        print("-" * 50)
        # Loop continues automatically to call client.messages.create again

    # Case B: Claude has finished its task and returned a final answer
    elif response.stop_reason == "end_turn":
        print("\n" + "="*20 + " Final Response " + "="*20)
        for content_block in response.content:
            if content_block.type == "text":
                print(content_block.text)
        break

    # Case C: Handle other edge cases (e.g., max tokens hit)
    else:
        print(f"Loop terminated due to unexpected stop reason: {response.stop_reason}")
        break