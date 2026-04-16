"""Smart medicine and supplement parsing with web-powered safety validation"""
import re
import json
import requests
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
from datetime import datetime, time

from app.ai_agent.config import ai_config


class MedicineType(Enum):
    PRESCRIPTION = "prescription"
    SUPPLEMENT = "supplement"
    VITAMIN = "vitamin"
    MINERAL = "mineral"
    HERBAL = "herbal"
    PROBIOTIC = "probiotic"


class TimingType(Enum):
    BEFORE_MEALS = "before_meals"
    AFTER_MEALS = "after_meals"
    WITH_MEALS = "with_meals"
    MORNING = "morning"
    EVENING = "evening"
    BEDTIME = "bedtime"
    ANYTIME = "anytime"


@dataclass
class ParsedMedicine:
    """Parsed medicine with dosage and timing information"""
    name: str
    generic_name: Optional[str]
    medicine_type: MedicineType
    dosage_amount: Optional[float]
    dosage_unit: Optional[str]
    frequency: str  # daily, twice_daily, weekly, etc.
    timing: TimingType
    specific_times: List[time]
    duration_days: Optional[int]
    instructions: str
    interactions: List[str]
    side_effects: List[str]
    safety_warnings: List[str]
    confidence: float


@dataclass
class ParsedMedicineRequest:
    """Complete parsed medicine request with multiple medicines"""
    description: str
    medicines: List[ParsedMedicine]
    missing_info: List[str]
    follow_up_questions: List[str]
    safety_alerts: List[str]
    confidence: float


class MedicineIntelligenceParser:
    """Intelligent medicine parsing with safety validation"""
    
    def __init__(self):
        self.medicine_db = MedicineDatabase()
        self.interaction_checker = InteractionChecker()
        self.dosage_validator = DosageValidator()
    
    def parse_medicine_request(self, description: str) -> ParsedMedicineRequest:
        """Parse natural language medicine request"""
        
        # Extract individual medicines
        medicines = self._extract_medicines(description)
        
        # Identify missing information
        missing_info = self._identify_missing_info(description, medicines)
        
        # Generate follow-up questions
        follow_up_questions = self._generate_follow_up_questions(medicines, missing_info)
        
        # Check for safety alerts
        safety_alerts = self._check_safety_alerts(medicines)
        
        # Calculate confidence
        confidence = sum(med.confidence for med in medicines) / len(medicines) if medicines else 0.5
        
        return ParsedMedicineRequest(
            description=description,
            medicines=medicines,
            missing_info=missing_info,
            follow_up_questions=follow_up_questions,
            safety_alerts=safety_alerts,
            confidence=confidence
        )
    
    def _extract_medicines(self, description: str) -> List[ParsedMedicine]:
        """Extract individual medicines from description"""
        medicines = []
        
        # Split by common separators
        parts = re.split(r'\s+and\s+|\s*,\s*|\s*\+\s*', description)
        
        for part in parts:
            part = part.strip()
            if not part:
                continue
            
            medicine = self._parse_single_medicine(part)
            if medicine:
                medicines.append(medicine)
        
        return medicines
    
    def _parse_single_medicine(self, text: str) -> Optional[ParsedMedicine]:
        """Parse a single medicine from text"""
        text = text.strip()
        
        # Extract medicine name
        medicine_name = self._extract_medicine_name(text)
        if not medicine_name:
            return None
        
        # Get medicine data from database
        medicine_data = self.medicine_db.get_medicine_data(medicine_name)
        if not medicine_data:
            # Create basic entry for unknown medicine
            medicine_data = self._create_unknown_medicine_data(medicine_name)
        
        # Extract dosage
        dosage_amount, dosage_unit = self._extract_dosage(text, medicine_data)
        
        # Extract timing
        timing, specific_times = self._extract_timing(text)
        
        # Extract frequency
        frequency = self._extract_frequency(text)
        
        # Extract duration
        duration_days = self._extract_duration(text)
        
        # Generate instructions
        instructions = self._generate_instructions(text, timing, frequency)
        
        return ParsedMedicine(
            name=medicine_data["name"],
            generic_name=medicine_data.get("generic_name"),
            medicine_type=medicine_data["type"],
            dosage_amount=dosage_amount,
            dosage_unit=dosage_unit,
            frequency=frequency,
            timing=timing,
            specific_times=specific_times,
            duration_days=duration_days,
            instructions=instructions,
            interactions=medicine_data.get("interactions", []),
            side_effects=medicine_data.get("side_effects", []),
            safety_warnings=medicine_data.get("warnings", []),
            confidence=medicine_data["confidence"]
        )
    
    def _extract_medicine_name(self, text: str) -> Optional[str]:
        """Extract medicine name from text"""
        text_lower = text.lower()
        
        # Remove common instruction words
        instruction_words = ["take", "remind", "me", "to", "taking", "have", "get", "need"]
        words = text_lower.split()
        filtered_words = [word for word in words if word not in instruction_words]
        
        # Look for medicine names
        medicine_keywords = [
            "omega", "vitamin", "magnesium", "calcium", "iron", "zinc", "protein",
            "creatine", "ashwagandha", "turmeric", "probiotics", "fish oil",
            "multivitamin", "b12", "d3", "c", "biotin", "collagen"
        ]
        
        for keyword in medicine_keywords:
            if keyword in text_lower:
                # Extract the full medicine name around this keyword
                return self._extract_full_medicine_name(text, keyword)
        
        # If no keywords found, try to extract from remaining words
        if filtered_words:
            return " ".join(filtered_words[:2])  # Take first 2 words as medicine name
        
        return None
    
    def _extract_full_medicine_name(self, text: str, keyword: str) -> str:
        """Extract full medicine name around a keyword"""
        text_lower = text.lower()
        words = text.split()
        
        # Find keyword position
        keyword_index = -1
        for i, word in enumerate(words):
            if keyword in word.lower():
                keyword_index = i
                break
        
        if keyword_index == -1:
            return keyword
        
        # Extract surrounding words that might be part of the medicine name
        start_index = max(0, keyword_index - 1)
        end_index = min(len(words), keyword_index + 3)
        
        # Filter out timing and instruction words
        timing_words = ["after", "before", "with", "during", "morning", "evening", "lunch", "dinner", "breakfast"]
        medicine_words = []
        
        for i in range(start_index, end_index):
            word = words[i].lower()
            if word not in timing_words and not re.match(r'\d+', word):
                medicine_words.append(words[i])
        
        return " ".join(medicine_words) if medicine_words else keyword
    
    def _extract_dosage(self, text: str, medicine_data: Dict) -> Tuple[Optional[float], Optional[str]]:
        """Extract dosage amount and unit"""
        
        # Common dosage patterns
        dosage_patterns = [
            r'(\d+(?:\.\d+)?)\s*(mg|milligrams?|g|grams?|mcg|micrograms?|iu|units?)',
            r'(\d+)\s*(capsules?|tablets?|pills?|drops?|ml|teaspoons?|tablespoons?)',
        ]
        
        for pattern in dosage_patterns:
            match = re.search(pattern, text.lower())
            if match:
                amount = float(match.group(1))
                unit = match.group(2)
                return amount, unit
        
        # If no dosage found, use default from medicine data
        default_dosage = medicine_data.get("default_dosage")
        if default_dosage:
            return default_dosage["amount"], default_dosage["unit"]
        
        return None, None
    
    def _extract_timing(self, text: str) -> Tuple[TimingType, List[time]]:
        """Extract timing information"""
        text_lower = text.lower()
        specific_times = []
        
        # Check for specific timing phrases
        if any(phrase in text_lower for phrase in ["after lunch", "after dinner", "after breakfast", "after meals", "after eating"]):
            return TimingType.AFTER_MEALS, specific_times
        elif any(phrase in text_lower for phrase in ["before lunch", "before dinner", "before breakfast", "before meals", "before eating"]):
            return TimingType.BEFORE_MEALS, specific_times
        elif any(phrase in text_lower for phrase in ["with lunch", "with dinner", "with breakfast", "with meals", "with food"]):
            return TimingType.WITH_MEALS, specific_times
        elif any(phrase in text_lower for phrase in ["morning", "am", "wake up", "breakfast time"]):
            specific_times.append(time(8, 0))  # 8 AM
            return TimingType.MORNING, specific_times
        elif any(phrase in text_lower for phrase in ["evening", "night", "pm", "dinner time"]):
            specific_times.append(time(18, 0))  # 6 PM
            return TimingType.EVENING, specific_times
        elif any(phrase in text_lower for phrase in ["bedtime", "before bed", "sleep", "night time"]):
            specific_times.append(time(22, 0))  # 10 PM
            return TimingType.BEDTIME, specific_times
        
        # Check for specific times (e.g., "at 9am", "at 6:30pm")
        time_pattern = r'(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)?'
        time_matches = re.findall(time_pattern, text_lower)
        
        for match in time_matches:
            hour, minute, ampm = match
            hour = int(hour)
            minute = int(minute) if minute else 0
            
            if ampm == 'pm' and hour != 12:
                hour += 12
            elif ampm == 'am' and hour == 12:
                hour = 0
            
            specific_times.append(time(hour, minute))
        
        if specific_times:
            return TimingType.ANYTIME, specific_times
        
        return TimingType.ANYTIME, specific_times
    
    def _extract_frequency(self, text: str) -> str:
        """Extract frequency information"""
        text_lower = text.lower()
        
        if any(phrase in text_lower for phrase in ["twice a day", "twice daily", "2x daily", "bid"]):
            return "twice_daily"
        elif any(phrase in text_lower for phrase in ["three times", "3x daily", "tid"]):
            return "three_times_daily"
        elif any(phrase in text_lower for phrase in ["once a week", "weekly", "every week"]):
            return "weekly"
        elif any(phrase in text_lower for phrase in ["every other day", "alternate days"]):
            return "every_other_day"
        elif any(phrase in text_lower for phrase in ["as needed", "prn", "when needed"]):
            return "as_needed"
        else:
            return "daily"  # Default
    
    def _extract_duration(self, text: str) -> Optional[int]:
        """Extract duration in days"""
        
        # Duration patterns
        duration_patterns = [
            r'for\s+(\d+)\s+days?',
            r'for\s+(\d+)\s+weeks?',
            r'for\s+(\d+)\s+months?',
        ]
        
        for pattern in duration_patterns:
            match = re.search(pattern, text.lower())
            if match:
                number = int(match.group(1))
                if "week" in pattern:
                    return number * 7
                elif "month" in pattern:
                    return number * 30
                else:
                    return number
        
        return None  # Ongoing/indefinite
    
    def _generate_instructions(self, text: str, timing: TimingType, frequency: str) -> str:
        """Generate clear instructions"""
        instructions = []
        
        # Frequency instruction
        if frequency == "daily":
            instructions.append("Take once daily")
        elif frequency == "twice_daily":
            instructions.append("Take twice daily")
        elif frequency == "weekly":
            instructions.append("Take once weekly")
        
        # Timing instruction
        if timing == TimingType.AFTER_MEALS:
            instructions.append("after meals")
        elif timing == TimingType.BEFORE_MEALS:
            instructions.append("before meals")
        elif timing == TimingType.WITH_MEALS:
            instructions.append("with meals")
        elif timing == TimingType.MORNING:
            instructions.append("in the morning")
        elif timing == TimingType.EVENING:
            instructions.append("in the evening")
        elif timing == TimingType.BEDTIME:
            instructions.append("at bedtime")
        
        return ", ".join(instructions) if instructions else "As directed"
    
    def _identify_missing_info(self, description: str, medicines: List[ParsedMedicine]) -> List[str]:
        """Identify missing information"""
        missing = []
        
        for medicine in medicines:
            if medicine.dosage_amount is None:
                missing.append(f"dosage_for_{medicine.name}")
            
            if medicine.timing == TimingType.ANYTIME and not medicine.specific_times:
                missing.append(f"timing_for_{medicine.name}")
        
        return missing
    
    def _generate_follow_up_questions(self, medicines: List[ParsedMedicine], missing_info: List[str]) -> List[str]:
        """Generate intelligent follow-up questions"""
        questions = []
        
        for medicine in medicines:
            if medicine.dosage_amount is None:
                # Suggest common dosages
                common_dosages = self.medicine_db.get_common_dosages(medicine.name)
                if common_dosages:
                    questions.append(f"What dosage of {medicine.name}? Common doses are {', '.join(common_dosages)}")
                else:
                    questions.append(f"What dosage of {medicine.name}? (e.g., '1000mg', '2 capsules')")
            
            if medicine.timing == TimingType.ANYTIME and not medicine.specific_times:
                questions.append(f"When do you prefer to take {medicine.name}? (morning, evening, with meals, etc.)")
        
        return questions[:2]  # Limit to 2 questions
    
    def _check_safety_alerts(self, medicines: List[ParsedMedicine]) -> List[str]:
        """Check for safety alerts and interactions"""
        alerts = []
        
        # Check individual medicine warnings
        for medicine in medicines:
            if medicine.safety_warnings:
                alerts.extend([f"{medicine.name}: {warning}" for warning in medicine.safety_warnings])
        
        # Check interactions between medicines
        if len(medicines) > 1:
            interactions = self.interaction_checker.check_interactions([med.name for med in medicines])
            alerts.extend(interactions)
        
        # Check dosage safety
        for medicine in medicines:
            if medicine.dosage_amount:
                dosage_warning = self.dosage_validator.validate_dosage(
                    medicine.name, medicine.dosage_amount, medicine.dosage_unit
                )
                if dosage_warning:
                    alerts.append(f"{medicine.name}: {dosage_warning}")
        
        return alerts
    
    def _create_unknown_medicine_data(self, medicine_name: str) -> Dict:
        """Create basic data for unknown medicine"""
        return {
            "name": medicine_name.title(),
            "type": MedicineType.SUPPLEMENT,
            "confidence": 0.5,
            "default_dosage": None,
            "interactions": [],
            "side_effects": [],
            "warnings": ["Unknown medicine - please verify dosage and safety with healthcare provider"]
        }


class MedicineDatabase:
    """Database of medicines with safety information"""
    
    def __init__(self):
        self.medicines = self._load_medicine_database()
    
    def get_medicine_data(self, medicine_name: str) -> Optional[Dict]:
        """Get medicine data by name"""
        medicine_name_lower = medicine_name.lower().strip()
        
        # Direct match
        if medicine_name_lower in self.medicines:
            return self.medicines[medicine_name_lower]
        
        # Partial match
        for key, value in self.medicines.items():
            if medicine_name_lower in key or any(word in medicine_name_lower for word in key.split()):
                return value
        
        return None
    
    def get_common_dosages(self, medicine_name: str) -> List[str]:
        """Get common dosages for a medicine"""
        medicine_data = self.get_medicine_data(medicine_name)
        if medicine_data and "common_dosages" in medicine_data:
            return medicine_data["common_dosages"]
        return []
    
    def _load_medicine_database(self) -> Dict:
        """Load medicine database with safety information"""
        return {
            # Omega-3 / Fish Oil
            "omega 3": {
                "name": "Omega-3",
                "generic_name": "Fish Oil",
                "type": MedicineType.SUPPLEMENT,
                "default_dosage": {"amount": 1000, "unit": "mg"},
                "common_dosages": ["1000mg", "1200mg", "2000mg"],
                "interactions": ["blood thinners"],
                "side_effects": ["fishy aftertaste", "digestive upset"],
                "warnings": ["May increase bleeding risk with blood thinners"],
                "confidence": 0.95
            },
            "fish oil": {
                "name": "Fish Oil",
                "generic_name": "Omega-3 Fatty Acids",
                "type": MedicineType.SUPPLEMENT,
                "default_dosage": {"amount": 1000, "unit": "mg"},
                "common_dosages": ["1000mg", "1200mg", "2000mg"],
                "interactions": ["blood thinners"],
                "side_effects": ["fishy aftertaste", "digestive upset"],
                "warnings": ["May increase bleeding risk with blood thinners"],
                "confidence": 0.95
            },
            
            # Ashwagandha
            "ashwagandha": {
                "name": "Ashwagandha",
                "generic_name": "Withania somnifera",
                "type": MedicineType.HERBAL,
                "default_dosage": {"amount": 300, "unit": "mg"},
                "common_dosages": ["300mg", "500mg", "600mg"],
                "interactions": ["sedatives", "immunosuppressants"],
                "side_effects": ["drowsiness", "stomach upset"],
                "warnings": ["May cause drowsiness - avoid before driving", "May affect blood sugar"],
                "confidence": 0.9
            },
            
            # Vitamin D
            "vitamin d": {
                "name": "Vitamin D3",
                "generic_name": "Cholecalciferol",
                "type": MedicineType.VITAMIN,
                "default_dosage": {"amount": 1000, "unit": "iu"},
                "common_dosages": ["1000 IU", "2000 IU", "4000 IU"],
                "interactions": ["thiazide diuretics"],
                "side_effects": ["nausea", "constipation"],
                "warnings": ["High doses may cause hypercalcemia"],
                "confidence": 0.95
            },
            "d3": {
                "name": "Vitamin D3",
                "generic_name": "Cholecalciferol",
                "type": MedicineType.VITAMIN,
                "default_dosage": {"amount": 1000, "unit": "iu"},
                "common_dosages": ["1000 IU", "2000 IU", "4000 IU"],
                "interactions": ["thiazide diuretics"],
                "side_effects": ["nausea", "constipation"],
                "warnings": ["High doses may cause hypercalcemia"],
                "confidence": 0.95
            },
            
            # Magnesium
            "magnesium": {
                "name": "Magnesium",
                "generic_name": "Magnesium Supplement",
                "type": MedicineType.MINERAL,
                "default_dosage": {"amount": 400, "unit": "mg"},
                "common_dosages": ["200mg", "400mg", "500mg"],
                "interactions": ["antibiotics", "calcium"],
                "side_effects": ["diarrhea", "stomach upset"],
                "warnings": ["Take 2 hours apart from calcium for better absorption"],
                "confidence": 0.9
            },
            
            # Vitamin B12
            "b12": {
                "name": "Vitamin B12",
                "generic_name": "Cyanocobalamin",
                "type": MedicineType.VITAMIN,
                "default_dosage": {"amount": 1000, "unit": "mcg"},
                "common_dosages": ["500mcg", "1000mcg", "2500mcg"],
                "interactions": [],
                "side_effects": ["mild diarrhea", "anxiety"],
                "warnings": [],
                "confidence": 0.95
            },
            
            # Vitamin C
            "vitamin c": {
                "name": "Vitamin C",
                "generic_name": "Ascorbic Acid",
                "type": MedicineType.VITAMIN,
                "default_dosage": {"amount": 1000, "unit": "mg"},
                "common_dosages": ["500mg", "1000mg", "2000mg"],
                "interactions": [],
                "side_effects": ["stomach upset", "diarrhea"],
                "warnings": ["High doses may cause kidney stones"],
                "confidence": 0.95
            },
            
            # Probiotics
            "probiotics": {
                "name": "Probiotics",
                "generic_name": "Beneficial Bacteria",
                "type": MedicineType.PROBIOTIC,
                "default_dosage": {"amount": 10, "unit": "billion CFU"},
                "common_dosages": ["5 billion CFU", "10 billion CFU", "50 billion CFU"],
                "interactions": ["antibiotics"],
                "side_effects": ["gas", "bloating"],
                "warnings": ["Take 2 hours apart from antibiotics"],
                "confidence": 0.85
            },
            
            # Protein Powder
            "protein": {
                "name": "Protein Powder",
                "generic_name": "Protein Supplement",
                "type": MedicineType.SUPPLEMENT,
                "default_dosage": {"amount": 25, "unit": "g"},
                "common_dosages": ["20g", "25g", "30g", "1 scoop"],
                "interactions": [],
                "side_effects": ["digestive upset"],
                "warnings": [],
                "confidence": 0.9
            },
            
            # Creatine
            "creatine": {
                "name": "Creatine",
                "generic_name": "Creatine Monohydrate",
                "type": MedicineType.SUPPLEMENT,
                "default_dosage": {"amount": 5, "unit": "g"},
                "common_dosages": ["3g", "5g", "10g"],
                "interactions": [],
                "side_effects": ["water retention", "stomach upset"],
                "warnings": ["Drink plenty of water", "May cause initial weight gain from water retention"],
                "confidence": 0.9
            }
        }


class InteractionChecker:
    """Check for medicine interactions via OpenFDA API + LLM fallback"""

    OPENFDA_URL = "https://api.fda.gov/drug/label.json"

    def check_interactions(self, medicine_names: List[str]) -> List[str]:
        """Check interactions: OpenFDA API → LLM knowledge → hardcoded pairs"""
        alerts = []

        for i, med1 in enumerate(medicine_names):
            for med2 in medicine_names[i + 1:]:
                # 1. Try OpenFDA
                fda_result = self._check_openfda(med1, med2)
                if fda_result:
                    alerts.append(fda_result)
                    continue

                # 2. Try LLM knowledge
                llm_result = self._check_via_llm(med1, med2)
                if llm_result:
                    alerts.append(llm_result)
                    continue

                # 3. Hardcoded fallback for most common pairs
                hardcoded = self._check_hardcoded(med1, med2)
                if hardcoded:
                    alerts.append(hardcoded)

        return alerts

    def _check_openfda(self, med1: str, med2: str) -> Optional[str]:
        """Query OpenFDA drug label API for interaction info"""
        try:
            response = requests.get(
                self.OPENFDA_URL,
                params={
                    "search": f'drug_interactions:"{med1}" AND drug_interactions:"{med2}"',
                    "limit": 1
                },
                timeout=3
            )
            if response.status_code == 200:
                data = response.json()
                results = data.get("results", [])
                if results:
                    interactions = results[0].get("drug_interactions", [""])[0]
                    if interactions and len(interactions) > 20:
                        # Truncate to a useful summary
                        summary = interactions[:300].split(".")[0]
                        return f"⚠️ {med1.title()} + {med2.title()}: {summary}"
        except Exception:
            pass
        return None

    def _check_via_llm(self, med1: str, med2: str) -> Optional[str]:
        """Use Groq LLM to check for known interactions"""
        try:
            from langchain_groq import ChatGroq
            from langchain.schema import HumanMessage, SystemMessage

            llm = ChatGroq(
                groq_api_key=ai_config.groq_api_key,
                model_name=ai_config.groq_model,
                temperature=0,
                max_tokens=ai_config.llm_max_tokens_short
            )

            messages = [
                SystemMessage(content=(
                    "You are a pharmacist. If there is a clinically significant interaction "
                    "between the two supplements/medicines, respond with ONE short sentence "
                    "describing it. If there is NO significant interaction, respond with exactly: NONE"
                )),
                HumanMessage(content=f"Interaction between {med1} and {med2}?")
            ]

            response = llm.invoke(messages)
            content = response.content.strip()

            if content.upper() != "NONE" and len(content) > 10:
                return f"⚠️ {med1.title()} + {med2.title()}: {content}"

        except Exception:
            pass
        return None

    def _check_hardcoded(self, med1: str, med2: str) -> Optional[str]:
        """Hardcoded fallback for most common supplement interactions"""
        pairs = {
            frozenset(["omega 3", "blood thinners"]): "Omega-3 may increase bleeding risk with blood thinners",
            frozenset(["magnesium", "calcium"]): "Magnesium and calcium compete for absorption - take 2 hours apart",
            frozenset(["ashwagandha", "sedatives"]): "Ashwagandha may enhance sedative effects",
            frozenset(["probiotics", "antibiotics"]): "Take probiotics 2 hours apart from antibiotics",
            frozenset(["iron", "calcium"]): "Iron and calcium inhibit each other's absorption - take separately",
            frozenset(["zinc", "copper"]): "High zinc supplementation can deplete copper levels",
            frozenset(["vitamin d", "magnesium"]): "Magnesium is needed to activate Vitamin D - good combination",
        }
        key = frozenset([med1.lower(), med2.lower()])
        return pairs.get(key)


class DosageValidator:
    """Validate medicine dosages for safety"""
    
    def validate_dosage(self, medicine_name: str, amount: float, unit: str) -> Optional[str]:
        """Validate if dosage is within safe limits"""
        
        # Safe dosage limits (daily)
        safe_limits = {
            "vitamin c": {"max": 2000, "unit": "mg", "warning": "High doses may cause kidney stones"},
            "vitamin d": {"max": 4000, "unit": "iu", "warning": "High doses may cause hypercalcemia"},
            "magnesium": {"max": 400, "unit": "mg", "warning": "High doses may cause diarrhea"},
            "omega 3": {"max": 3000, "unit": "mg", "warning": "High doses may increase bleeding risk"},
            "ashwagandha": {"max": 1000, "unit": "mg", "warning": "High doses may cause excessive sedation"}
        }
        
        medicine_key = medicine_name.lower()
        if medicine_key in safe_limits:
            limit_data = safe_limits[medicine_key]
            
            # Convert units if needed
            if unit.lower() == limit_data["unit"]:
                if amount > limit_data["max"]:
                    return f"Dosage of {amount}{unit} exceeds recommended maximum of {limit_data['max']}{limit_data['unit']}. {limit_data['warning']}"
        
        return None