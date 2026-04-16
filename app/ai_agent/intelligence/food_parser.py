"""Smart food parsing with nutrition database integration"""
import re
import requests
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from app.ai_agent.config import ai_config


@dataclass
class FoodItem:
    name: str
    quantity: float
    unit: str
    calories_per_100g: float
    protein_per_100g: float
    carbs_per_100g: float
    fat_per_100g: float
    fiber_per_100g: float
    sugar_per_100g: float
    total_calories: float
    total_protein: float
    total_carbs: float
    total_fat: float
    total_fiber: float
    total_sugar: float
    confidence: float = 1.0
    source: str = "local"  # local | usda | llm | estimate


@dataclass
class ParsedMeal:
    description: str
    food_items: List[FoodItem]
    total_calories: float
    total_protein: float
    total_carbs: float
    total_fat: float
    total_fiber: float
    total_sugar: float
    meal_type: str
    cooking_methods: List[str]
    missing_info: List[str]
    confidence: float


class FoodIntelligenceParser:
    """Intelligent food parsing - local DB → USDA API → LLM fallback"""

    def __init__(self):
        self.nutrition_db = NutritionDatabase()
        self.portion_estimator = PortionEstimator()
        self.cooking_adjuster = CookingMethodAdjuster()

    def parse_meal_description(self, description: str) -> ParsedMeal:
        meal_type = self._extract_meal_type(description)
        cooking_methods = self._extract_cooking_methods(description)
        food_items = self._parse_food_items(description)

        total_calories = sum(i.total_calories for i in food_items)
        total_protein = sum(i.total_protein for i in food_items)
        total_carbs = sum(i.total_carbs for i in food_items)
        total_fat = sum(i.total_fat for i in food_items)
        total_fiber = sum(i.total_fiber for i in food_items)
        total_sugar = sum(i.total_sugar for i in food_items)
        missing_info = self._identify_missing_info(description, food_items)
        confidence = sum(i.confidence for i in food_items) / len(food_items) if food_items else 0.5

        return ParsedMeal(
            description=description,
            food_items=food_items,
            total_calories=total_calories,
            total_protein=total_protein,
            total_carbs=total_carbs,
            total_fat=total_fat,
            total_fiber=total_fiber,
            total_sugar=total_sugar,
            meal_type=meal_type,
            cooking_methods=cooking_methods,
            missing_info=missing_info,
            confidence=confidence
        )

    def _extract_meal_type(self, description: str) -> str:
        d = description.lower()
        if any(w in d for w in ["breakfast", "morning", "cereal", "oatmeal", "eggs"]):
            return "breakfast"
        elif any(w in d for w in ["lunch", "noon", "sandwich", "salad"]):
            return "lunch"
        elif any(w in d for w in ["dinner", "evening", "supper"]):
            return "dinner"
        return "snack"

    def _extract_cooking_methods(self, description: str) -> List[str]:
        methods = []
        d = description.lower()
        for method, keywords in {
            "grilled": ["grilled", "grill"],
            "roasted": ["roasted", "roast"],
            "fried": ["fried", "fry"],
            "baked": ["baked", "bake"],
            "steamed": ["steamed", "steam"],
            "boiled": ["boiled", "boil"],
            "sauteed": ["sauteed", "saute"],
            "raw": ["raw", "fresh"]
        }.items():
            if any(k in d for k in keywords):
                methods.append(method)
        return methods

    def _parse_food_items(self, description: str) -> List[FoodItem]:
        food_items = []
        parts = re.split(r'[,\+&]|\s+and\s+|\s+with\s+', description)
        for part in parts:
            part = part.strip()
            if not part:
                continue
            item = self._parse_single_food_item(part)
            if item:
                food_items.append(item)
        return food_items

    def _parse_single_food_item(self, text: str) -> Optional[FoodItem]:
        text = text.strip()
        patterns = [
            r'(\d+(?:\.\d+)?)\s*(g|grams?|kg|kilograms?)\s+(?:of\s+)?(.+)',
            r'(\d+)\s+(eggs?|slices?|pieces?|cups?|tbsp|tsp|tablespoons?|teaspoons?)\s+(?:of\s+)?(.+)',
            r'(small|medium|large|extra\s+large)\s+(.+)',
            r'(a|an|one)\s+(.+)',
        ]
        for pattern in patterns:
            match = re.match(pattern, text, re.IGNORECASE)
            if match:
                return self._create_food_item_from_match(match, text)
        return self._create_food_item_from_name(text)

    def _create_food_item_from_match(self, match, original_text: str) -> Optional[FoodItem]:
        groups = match.groups()
        if len(groups) != 3:
            return None

        quantity_str, unit, food_name = groups
        try:
            qty_map = {"a": 1.0, "an": 1.0, "one": 1.0, "small": 0.8,
                       "medium": 1.0, "large": 1.3, "extra large": 1.5}
            quantity = qty_map.get(quantity_str.lower(), float(quantity_str))
        except ValueError:
            quantity = 1.0

        nutrition_data = self.nutrition_db.get_nutrition_data(food_name.strip())
        if not nutrition_data:
            return None

        weight_in_grams = self.portion_estimator.convert_to_grams(quantity, unit, food_name)
        multiplier = weight_in_grams / 100.0

        return FoodItem(
            name=food_name.strip(),
            quantity=quantity,
            unit=unit,
            calories_per_100g=nutrition_data["calories"],
            protein_per_100g=nutrition_data["protein"],
            carbs_per_100g=nutrition_data["carbs"],
            fat_per_100g=nutrition_data["fat"],
            fiber_per_100g=nutrition_data["fiber"],
            sugar_per_100g=nutrition_data["sugar"],
            total_calories=nutrition_data["calories"] * multiplier,
            total_protein=nutrition_data["protein"] * multiplier,
            total_carbs=nutrition_data["carbs"] * multiplier,
            total_fat=nutrition_data["fat"] * multiplier,
            total_fiber=nutrition_data["fiber"] * multiplier,
            total_sugar=nutrition_data["sugar"] * multiplier,
            confidence=nutrition_data["confidence"],
            source=nutrition_data.get("source", "local")
        )

    def _create_food_item_from_name(self, food_name: str) -> Optional[FoodItem]:
        nutrition_data = self.nutrition_db.get_nutrition_data(food_name)
        if not nutrition_data:
            return None

        weight_in_grams = self.portion_estimator.estimate_serving_size(food_name)
        multiplier = weight_in_grams / 100.0

        return FoodItem(
            name=food_name,
            quantity=1.0,
            unit="serving",
            calories_per_100g=nutrition_data["calories"],
            protein_per_100g=nutrition_data["protein"],
            carbs_per_100g=nutrition_data["carbs"],
            fat_per_100g=nutrition_data["fat"],
            fiber_per_100g=nutrition_data["fiber"],
            sugar_per_100g=nutrition_data["sugar"],
            total_calories=nutrition_data["calories"] * multiplier,
            total_protein=nutrition_data["protein"] * multiplier,
            total_carbs=nutrition_data["carbs"] * multiplier,
            total_fat=nutrition_data["fat"] * multiplier,
            total_fiber=nutrition_data["fiber"] * multiplier,
            total_sugar=nutrition_data["sugar"] * multiplier,
            confidence=nutrition_data["confidence"] * 0.7,
            source=nutrition_data.get("source", "local")
        )

    def _identify_missing_info(self, description: str, food_items: List[FoodItem]) -> List[str]:
        missing = []
        if any(t in description.lower() for t in ["some", "a bit", "little", "lot", "bunch"]):
            missing.append("specific_quantities")
        for item in food_items:
            if item.unit == "serving" and item.confidence < 0.8:
                missing.append(f"portion_size_for_{item.name}")
        if "fried" in description.lower() and "oil" not in description.lower():
            missing.append("cooking_oil_amount")
        return missing


class NutritionDatabase:
    """Nutrition lookup: local DB → USDA FoodData Central → LLM estimate"""

    USDA_BASE_URL = "https://api.nal.usda.gov/fdc/v1/foods/search"

    def __init__(self):
        self.local_db = self._load_local_nutrition_db()
        self._cache: Dict[str, Dict] = {}  # In-memory cache for USDA results

    def get_nutrition_data(self, food_name: str) -> Optional[Dict]:
        """Fallback chain: local → USDA → LLM estimate"""
        # 1. Local DB
        local = self._search_local_db(food_name)
        if local:
            return local

        # 2. USDA FoodData Central (free, no key required)
        usda = self._search_usda(food_name)
        if usda:
            return usda

        # 3. LLM-based estimate (via Groq - uses model's knowledge)
        llm = self._estimate_via_llm(food_name)
        if llm:
            return llm

        # 4. Category-based fallback
        return self._estimate_nutrition_data(food_name)

    def _search_usda(self, food_name: str) -> Optional[Dict]:
        """Query USDA FoodData Central API (free, no API key needed)"""
        cache_key = food_name.lower().strip()
        if cache_key in self._cache:
            return self._cache[cache_key]

        try:
            response = requests.get(
                self.USDA_BASE_URL,
                params={
                    "query": food_name,
                    "dataType": ["SR Legacy", "Foundation"],
                    "pageSize": 1
                },
                timeout=3
            )
            if response.status_code != 200:
                return None

            data = response.json()
            foods = data.get("foods", [])
            if not foods:
                return None

            food = foods[0]
            nutrients = {n["nutrientName"]: n["value"] for n in food.get("foodNutrients", [])}

            result = {
                "calories": nutrients.get("Energy", 0),
                "protein": nutrients.get("Protein", 0),
                "carbs": nutrients.get("Carbohydrate, by difference", 0),
                "fat": nutrients.get("Total lipid (fat)", 0),
                "fiber": nutrients.get("Fiber, total dietary", 0),
                "sugar": nutrients.get("Sugars, total including NLEA", 0),
                "confidence": 0.9,
                "source": "usda"
            }

            self._cache[cache_key] = result
            return result

        except Exception:
            return None

    def _estimate_via_llm(self, food_name: str) -> Optional[Dict]:
        """Use Groq LLM to estimate nutrition for unknown foods"""
        try:
            from langchain_groq import ChatGroq
            from langchain.schema import HumanMessage, SystemMessage

            llm = ChatGroq(
                groq_api_key=ai_config.groq_api_key,
                model_name=ai_config.groq_model,
                temperature=0,
                max_tokens=ai_config.llm_max_tokens_medium
            )

            messages = [
                SystemMessage(content=(
                    "You are a nutrition expert. Given a food name, return ONLY a JSON object "
                    "with per-100g values: calories, protein, carbs, fat, fiber, sugar. "
                    "No explanation, just the JSON."
                )),
                HumanMessage(content=f"Nutrition per 100g for: {food_name}")
            ]

            response = llm.invoke(messages)
            content = response.content.strip()

            # Extract JSON from response
            import json
            json_match = re.search(r'\{[^}]+\}', content)
            if json_match:
                data = json.loads(json_match.group())
                return {
                    "calories": float(data.get("calories", 100)),
                    "protein": float(data.get("protein", 3)),
                    "carbs": float(data.get("carbs", 15)),
                    "fat": float(data.get("fat", 3)),
                    "fiber": float(data.get("fiber", 2)),
                    "sugar": float(data.get("sugar", 5)),
                    "confidence": 0.75,
                    "source": "llm"
                }
        except Exception:
            pass
        return None

    def _load_local_nutrition_db(self) -> Dict:
        return {
            "chicken breast": {"calories": 165, "protein": 31, "carbs": 0, "fat": 3.6, "fiber": 0, "sugar": 0, "confidence": 0.95, "source": "local"},
            "eggs": {"calories": 155, "protein": 13, "carbs": 1.1, "fat": 11, "fiber": 0, "sugar": 1.1, "confidence": 0.95, "source": "local"},
            "salmon": {"calories": 208, "protein": 20, "carbs": 0, "fat": 12, "fiber": 0, "sugar": 0, "confidence": 0.95, "source": "local"},
            "tuna": {"calories": 144, "protein": 23, "carbs": 0, "fat": 5, "fiber": 0, "sugar": 0, "confidence": 0.95, "source": "local"},
            "rice": {"calories": 130, "protein": 2.7, "carbs": 28, "fat": 0.3, "fiber": 0.4, "sugar": 0.1, "confidence": 0.9, "source": "local"},
            "pasta": {"calories": 131, "protein": 5, "carbs": 25, "fat": 1.1, "fiber": 1.8, "sugar": 0.8, "confidence": 0.9, "source": "local"},
            "bread": {"calories": 265, "protein": 9, "carbs": 49, "fat": 3.2, "fiber": 2.7, "sugar": 5, "confidence": 0.85, "source": "local"},
            "oatmeal": {"calories": 68, "protein": 2.4, "carbs": 12, "fat": 1.4, "fiber": 1.7, "sugar": 0.3, "confidence": 0.9, "source": "local"},
            "apple": {"calories": 52, "protein": 0.3, "carbs": 14, "fat": 0.2, "fiber": 2.4, "sugar": 10, "confidence": 0.9, "source": "local"},
            "banana": {"calories": 89, "protein": 1.1, "carbs": 23, "fat": 0.3, "fiber": 2.6, "sugar": 12, "confidence": 0.9, "source": "local"},
            "orange": {"calories": 47, "protein": 0.9, "carbs": 12, "fat": 0.1, "fiber": 2.4, "sugar": 9, "confidence": 0.9, "source": "local"},
            "broccoli": {"calories": 34, "protein": 2.8, "carbs": 7, "fat": 0.4, "fiber": 2.6, "sugar": 1.5, "confidence": 0.9, "source": "local"},
            "spinach": {"calories": 23, "protein": 2.9, "carbs": 3.6, "fat": 0.4, "fiber": 2.2, "sugar": 0.4, "confidence": 0.9, "source": "local"},
            "carrots": {"calories": 41, "protein": 0.9, "carbs": 10, "fat": 0.2, "fiber": 2.8, "sugar": 4.7, "confidence": 0.9, "source": "local"},
            "olive oil": {"calories": 884, "protein": 0, "carbs": 0, "fat": 100, "fiber": 0, "sugar": 0, "confidence": 0.95, "source": "local"},
            "butter": {"calories": 717, "protein": 0.9, "carbs": 0.1, "fat": 81, "fiber": 0, "sugar": 0.1, "confidence": 0.95, "source": "local"},
            "avocado": {"calories": 160, "protein": 2, "carbs": 9, "fat": 15, "fiber": 7, "sugar": 0.7, "confidence": 0.9, "source": "local"},
        }

    def _search_local_db(self, food_name: str) -> Optional[Dict]:
        food_name_lower = food_name.lower().strip()
        if food_name_lower in self.local_db:
            return self.local_db[food_name_lower]
        for key, value in self.local_db.items():
            if food_name_lower in key or key in food_name_lower:
                return value
        return None

    def _estimate_nutrition_data(self, food_name: str) -> Dict:
        """Last resort category-based estimate"""
        f = food_name.lower()
        if any(w in f for w in ["chicken", "beef", "pork", "fish", "meat"]):
            return {"calories": 200, "protein": 25, "carbs": 0, "fat": 8, "fiber": 0, "sugar": 0, "confidence": 0.5, "source": "estimate"}
        elif any(w in f for w in ["rice", "pasta", "bread", "cereal"]):
            return {"calories": 150, "protein": 5, "carbs": 30, "fat": 1, "fiber": 2, "sugar": 2, "confidence": 0.5, "source": "estimate"}
        elif any(w in f for w in ["apple", "banana", "orange", "fruit"]):
            return {"calories": 60, "protein": 1, "carbs": 15, "fat": 0, "fiber": 3, "sugar": 12, "confidence": 0.5, "source": "estimate"}
        elif any(w in f for w in ["vegetable", "salad", "greens"]):
            return {"calories": 25, "protein": 2, "carbs": 5, "fat": 0, "fiber": 3, "sugar": 2, "confidence": 0.5, "source": "estimate"}
        return {"calories": 100, "protein": 3, "carbs": 15, "fat": 3, "fiber": 2, "sugar": 5, "confidence": 0.3, "source": "estimate"}


class PortionEstimator:
    def convert_to_grams(self, quantity: float, unit: str, food_name: str) -> float:
        u = unit.lower()
        f = food_name.lower()
        if u in ["g", "gram", "grams"]: return quantity
        elif u in ["kg", "kilogram", "kilograms"]: return quantity * 1000
        elif u in ["cup", "cups"]:
            if "rice" in f: return quantity * 185
            elif "pasta" in f: return quantity * 140
            return quantity * 150
        elif u in ["tbsp", "tablespoon", "tablespoons"]: return quantity * 15
        elif u in ["tsp", "teaspoon", "teaspoons"]: return quantity * 5
        elif u in ["egg", "eggs"]: return quantity * 50
        elif u in ["slice", "slices"]: return quantity * 25 if "bread" in f else quantity * 30
        elif u in ["piece", "pieces"]: return quantity * 100
        return self.estimate_serving_size(food_name) * quantity

    def estimate_serving_size(self, food_name: str) -> float:
        f = food_name.lower()
        if "apple" in f: return 180
        elif "banana" in f: return 120
        elif "orange" in f: return 150
        elif "chicken" in f: return 150
        elif "salmon" in f: return 150
        return 100


class CookingMethodAdjuster:
    def adjust_for_cooking(self, nutrition_data: Dict, cooking_methods: List[str]) -> Dict:
        adjusted = nutrition_data.copy()
        for method in cooking_methods:
            if method == "fried":
                adjusted["calories"] += 120
                adjusted["fat"] += 14
            elif method in ["roasted", "baked"]:
                adjusted["calories"] += 30
                adjusted["fat"] += 3
            elif method in ["steamed", "boiled"]:
                adjusted["calories"] = int(adjusted["calories"] * 0.98)
        return adjusted


@dataclass
class FoodItem:
    """Parsed food item with nutrition data"""
    name: str
    quantity: float
    unit: str
    calories_per_100g: float
    protein_per_100g: float
    carbs_per_100g: float
    fat_per_100g: float
    fiber_per_100g: float
    sugar_per_100g: float
    total_calories: float
    total_protein: float
    total_carbs: float
    total_fat: float
    total_fiber: float
    total_sugar: float
    confidence: float = 1.0


@dataclass
class ParsedMeal:
    """Complete parsed meal with all food items"""
    description: str
    food_items: List[FoodItem]
    total_calories: float
    total_protein: float
    total_carbs: float
    total_fat: float
    total_fiber: float
    total_sugar: float
    meal_type: str
    cooking_methods: List[str]
    missing_info: List[str]
    confidence: float


class FoodIntelligenceParser:
    """Intelligent food parsing with nutrition database integration"""
    
    def __init__(self):
        self.nutrition_db = NutritionDatabase()
        self.portion_estimator = PortionEstimator()
        self.cooking_adjuster = CookingMethodAdjuster()
    
    def parse_meal_description(self, description: str) -> ParsedMeal:
        """Parse natural language meal description into structured data"""
        
        # Extract meal type
        meal_type = self._extract_meal_type(description)
        
        # Extract cooking methods
        cooking_methods = self._extract_cooking_methods(description)
        
        # Parse individual food items
        food_items = self._parse_food_items(description)
        
        # Calculate totals
        total_calories = sum(item.total_calories for item in food_items)
        total_protein = sum(item.total_protein for item in food_items)
        total_carbs = sum(item.total_carbs for item in food_items)
        total_fat = sum(item.total_fat for item in food_items)
        total_fiber = sum(item.total_fiber for item in food_items)
        total_sugar = sum(item.total_sugar for item in food_items)
        
        # Identify missing information
        missing_info = self._identify_missing_info(description, food_items)
        
        # Calculate overall confidence
        confidence = sum(item.confidence for item in food_items) / len(food_items) if food_items else 0.5
        
        return ParsedMeal(
            description=description,
            food_items=food_items,
            total_calories=total_calories,
            total_protein=total_protein,
            total_carbs=total_carbs,
            total_fat=total_fat,
            total_fiber=total_fiber,
            total_sugar=total_sugar,
            meal_type=meal_type,
            cooking_methods=cooking_methods,
            missing_info=missing_info,
            confidence=confidence
        )
    
    def _extract_meal_type(self, description: str) -> str:
        """Extract meal type from description"""
        description_lower = description.lower()
        
        if any(word in description_lower for word in ["breakfast", "morning", "cereal", "oatmeal", "eggs"]):
            return "breakfast"
        elif any(word in description_lower for word in ["lunch", "noon", "sandwich", "salad"]):
            return "lunch"
        elif any(word in description_lower for word in ["dinner", "evening", "supper"]):
            return "dinner"
        else:
            return "snack"
    
    def _extract_cooking_methods(self, description: str) -> List[str]:
        """Extract cooking methods from description"""
        cooking_methods = []
        description_lower = description.lower()
        
        method_keywords = {
            "grilled": ["grilled", "grill"],
            "roasted": ["roasted", "roast"],
            "fried": ["fried", "fry"],
            "baked": ["baked", "bake"],
            "steamed": ["steamed", "steam"],
            "boiled": ["boiled", "boil"],
            "sauteed": ["sauteed", "saute"],
            "raw": ["raw", "fresh"]
        }
        
        for method, keywords in method_keywords.items():
            if any(keyword in description_lower for keyword in keywords):
                cooking_methods.append(method)
        
        return cooking_methods
    
    def _parse_food_items(self, description: str) -> List[FoodItem]:
        """Parse individual food items from description"""
        food_items = []
        
        # Common food patterns with quantities
        patterns = [
            r'(\d+(?:\.\d+)?)\s*(g|grams?|kg|kilograms?)\s+(?:of\s+)?([^,\+\n]+)',  # 100g chicken
            r'(\d+)\s+(eggs?|slices?|pieces?|cups?|tbsp|tsp|tablespoons?|teaspoons?)\s+(?:of\s+)?([^,\+\n]+)',  # 2 eggs
            r'(small|medium|large|extra\s+large)\s+([^,\+\n]+)',  # large apple
            r'(a|an|one)\s+([^,\+\n]+)',  # an apple
        ]
        
        # Split by common separators
        parts = re.split(r'[,\+&]|\s+and\s+|\s+with\s+', description)
        
        for part in parts:
            part = part.strip()
            if not part:
                continue
                
            food_item = self._parse_single_food_item(part)
            if food_item:
                food_items.append(food_item)
        
        return food_items
    
    def _parse_single_food_item(self, text: str) -> Optional[FoodItem]:
        """Parse a single food item from text"""
        text = text.strip()
        
        # Try different parsing patterns
        patterns = [
            r'(\d+(?:\.\d+)?)\s*(g|grams?|kg|kilograms?)\s+(?:of\s+)?(.+)',  # 100g chicken
            r'(\d+)\s+(eggs?|slices?|pieces?|cups?|tbsp|tsp|tablespoons?|teaspoons?)\s+(?:of\s+)?(.+)',  # 2 eggs
            r'(small|medium|large|extra\s+large)\s+(.+)',  # large apple
            r'(a|an|one)\s+(.+)',  # an apple
        ]
        
        for pattern in patterns:
            match = re.match(pattern, text, re.IGNORECASE)
            if match:
                return self._create_food_item_from_match(match, text)
        
        # If no pattern matches, try to parse as just food name
        return self._create_food_item_from_name(text)
    
    def _create_food_item_from_match(self, match, original_text: str) -> Optional[FoodItem]:
        """Create food item from regex match"""
        groups = match.groups()
        
        if len(groups) == 3:
            quantity_str, unit, food_name = groups
            
            # Convert quantity to float
            try:
                if quantity_str.lower() in ["a", "an", "one"]:
                    quantity = 1.0
                elif quantity_str.lower() == "small":
                    quantity = 0.8
                elif quantity_str.lower() == "medium":
                    quantity = 1.0
                elif quantity_str.lower() == "large":
                    quantity = 1.3
                elif quantity_str.lower() == "extra large":
                    quantity = 1.5
                else:
                    quantity = float(quantity_str)
            except ValueError:
                quantity = 1.0
            
            # Get nutrition data
            nutrition_data = self.nutrition_db.get_nutrition_data(food_name.strip())
            if not nutrition_data:
                return None
            
            # Convert to standard 100g values
            weight_in_grams = self.portion_estimator.convert_to_grams(quantity, unit, food_name)
            
            # Calculate totals
            multiplier = weight_in_grams / 100.0
            
            return FoodItem(
                name=food_name.strip(),
                quantity=quantity,
                unit=unit,
                calories_per_100g=nutrition_data["calories"],
                protein_per_100g=nutrition_data["protein"],
                carbs_per_100g=nutrition_data["carbs"],
                fat_per_100g=nutrition_data["fat"],
                fiber_per_100g=nutrition_data["fiber"],
                sugar_per_100g=nutrition_data["sugar"],
                total_calories=nutrition_data["calories"] * multiplier,
                total_protein=nutrition_data["protein"] * multiplier,
                total_carbs=nutrition_data["carbs"] * multiplier,
                total_fat=nutrition_data["fat"] * multiplier,
                total_fiber=nutrition_data["fiber"] * multiplier,
                total_sugar=nutrition_data["sugar"] * multiplier,
                confidence=nutrition_data["confidence"]
            )
        
        return None
    
    def _create_food_item_from_name(self, food_name: str) -> Optional[FoodItem]:
        """Create food item from just the name (assume 1 serving)"""
        nutrition_data = self.nutrition_db.get_nutrition_data(food_name)
        if not nutrition_data:
            return None
        
        # Assume 1 medium serving
        weight_in_grams = self.portion_estimator.estimate_serving_size(food_name)
        multiplier = weight_in_grams / 100.0
        
        return FoodItem(
            name=food_name,
            quantity=1.0,
            unit="serving",
            calories_per_100g=nutrition_data["calories"],
            protein_per_100g=nutrition_data["protein"],
            carbs_per_100g=nutrition_data["carbs"],
            fat_per_100g=nutrition_data["fat"],
            fiber_per_100g=nutrition_data["fiber"],
            sugar_per_100g=nutrition_data["sugar"],
            total_calories=nutrition_data["calories"] * multiplier,
            total_protein=nutrition_data["protein"] * multiplier,
            total_carbs=nutrition_data["carbs"] * multiplier,
            total_fat=nutrition_data["fat"] * multiplier,
            total_fiber=nutrition_data["fiber"] * multiplier,
            total_sugar=nutrition_data["sugar"] * multiplier,
            confidence=nutrition_data["confidence"] * 0.7  # Lower confidence for assumed portions
        )
    
    def _identify_missing_info(self, description: str, food_items: List[FoodItem]) -> List[str]:
        """Identify what information is missing for better accuracy"""
        missing = []
        
        # Check for vague quantities
        vague_terms = ["some", "a bit", "little", "lot", "bunch"]
        if any(term in description.lower() for term in vague_terms):
            missing.append("specific_quantities")
        
        # Check for items without clear portions
        for item in food_items:
            if item.unit == "serving" and item.confidence < 0.8:
                missing.append(f"portion_size_for_{item.name}")
        
        # Check for cooking methods that affect calories
        if "fried" in description.lower() and "oil" not in description.lower():
            missing.append("cooking_oil_amount")
        
        return missing
            if method == "fried":
                # Add oil calories (assume 1 tbsp oil per serving)
                adjusted["calories"] += 120
                adjusted["fat"] += 14
            elif method == "roasted" or method == "baked":
                # Minimal oil addition
                adjusted["calories"] += 30
                adjusted["fat"] += 3
            elif method == "grilled":
                # No additional calories
                pass
            elif method == "steamed" or method == "boiled":
                # No additional calories, might reduce some nutrients slightly
                adjusted["calories"] *= 0.98
        
        return adjusted