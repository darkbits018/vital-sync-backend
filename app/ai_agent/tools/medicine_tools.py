"""Medicine tool descriptions and metadata"""

MEDICINE_TOOL_DESCRIPTIONS = {
    "add_medicine": {
        "name": "add_medicine",
        "description": (
            "Add medicines or supplements with reminders and safety checks. "
            "Input: medicine name and timing (e.g. 'omega 3 1000mg after lunch')."
        ),
        "input_example": "omega 3 1000mg after lunch and ashwagandha 300mg after dinner",
        "output_example": "✅ Omega-3 - 1000mg (after meals)\n✅ Ashwagandha - 300mg (after meals)\n⚠️ Ashwagandha: May cause drowsiness"
    },
}
