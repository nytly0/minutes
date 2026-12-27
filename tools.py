from alarms import reset_alarms, set_alarm
from memory import remember

TOOL_DECLARATIONS = [
    {
        "function_declarations": [
            {
                "name": "remember",
                "description": "Save a lasting fact about the user.",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {"fact": {"type": "STRING"}},
                    "required": ["fact"],
                },
            },
            {
                "name": "set_alarm",
                "description": "Set an alarm or timer.",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "label": {"type": "STRING"},
                        "minutes_from_now": {"type": "INTEGER"},
                        "time_24h": {
                            "type": "STRING",
                            "description": "HH:MM, 24 hour",
                        },
                    },
                },
            },
            {
                "name": "reset",
                "description": "Stop the active alarm and cancel all scheduled alarms.",
                "parameters": {"type": "OBJECT", "properties": {}},
            },
        ]
    }
]


async def handle_tool_call(name, args):
    if not isinstance(args, dict):
        return {"error": "Tool arguments must be an object."}

    if name == "remember":
        fact = args.get("fact")
        if not isinstance(fact, str):
            return {"error": "The fact to remember must be text."}
        try:
            remember(fact)
        except OSError as error:
            return {"error": str(error)}
        print("[saved]", fact)
        return {"result": "saved"}

    if name == "set_alarm":
        try:
            label, alarm_at = set_alarm(args)
        except (ValueError, OSError) as error:
            return {"error": str(error)}
        alarm_time = alarm_at.strftime("%I:%M %p")
        print(f"[alarm set] {label} at {alarm_time}", flush=True)
        return {"result": f"Alarm set for {label} at {alarm_time}."}

    if name == "reset":
        try:
            await reset_alarms()
        except OSError as error:
            return {"error": str(error)}
        print("[alarms reset]")
        return {"result": "All alarms reset."}

    return {"error": f"Unknown tool: {name}"}
