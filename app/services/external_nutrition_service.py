"""
External nutrition data service for food search and barcode lookup
"""
import httpx
import asyncio
from typing import Optional, List, Dict, Any
from pydantic import BaseModel
from app.config import settings
import logging

logger = logging.getLogger(__name__)


class NutritionSearchResult(BaseModel):
    """Standardized nutrition search result"""
    food_id: str
    name: str
    brand: Optional[str] = None
    calories_per_100g: float
    protein_per_100g: float
    carbs_per_100g: float
    fat_per_100g: float
    fiber_per_100g: Optional[float] = None
    sugar_per_100g: Optional[float] = None
    serving_size: Optional[str] = None
    serving_weight_g: Optional[float] = None
    source: str  # "usda", "edamam", "openfoodfacts"


class BarcodeResult(BaseModel):
    """Barcode lookup result"""
    barcode: str
    product_name: str
    brand: Optional[str] = None
    nutrition: NutritionSearchResult
    image_url: Optional[str] = None


class ExternalNutritionService:
    """Service for external nutrition data APIs - Free services only"""
    
    def __init__(self):
        self.client = httpx.AsyncClient(timeout=10.0)
        self.usda_api_key = getattr(settings, 'USDA_API_KEY', None)
    
    async def search_foods(self, query: str, limit: int = 20) -> List[NutritionSearchResult]:
        """
        Search for foods using free databases only
        
        Args:
            query: Search term
            limit: Maximum results
            
        Returns:
            List of nutrition search results from USDA and Open Food Facts
        """
        results = []
        
        # Try USDA first (most accurate, free with API key)
        if self.usda_api_key:
            usda_results = await self._search_usda(query, limit // 2)
            results.extend(usda_results)
        
        # Use Open Food Facts for additional results (completely free)
        remaining = limit - len(results)
        if remaining > 0:
            off_results = await self._search_openfoodfacts(query, remaining)
            results.extend(off_results)
        
        return results[:limit]
    
    async def lookup_barcode(self, barcode: str) -> Optional[BarcodeResult]:
        """
        Look up nutrition data by barcode
        
        Args:
            barcode: Product barcode
            
        Returns:
            Barcode result or None if not found
        """
        # Try Open Food Facts first (free and good barcode coverage)
        result = await self._lookup_barcode_openfoodfacts(barcode)
        if result:
            return result
        
        # Try Edamam if available
        if self.edamam_app_id:
            result = await self._lookup_barcode_edamam(barcode)
            if result:
                return result
        
        return None
    
    async def _search_usda(self, query: str, limit: int) -> List[NutritionSearchResult]:
        """Search USDA FoodData Central"""
        if not self.usda_api_key:
            return []
        
        try:
            url = "https://api.nal.usda.gov/fdc/v1/foods/search"
            params = {
                "query": query,
                "pageSize": limit,
                "api_key": self.usda_api_key,
                "dataType": ["Foundation", "SR Legacy"]
            }
            
            response = await self.client.get(url, params=params)
            response.raise_for_status()
            data = response.json()
            
            results = []
            for food in data.get("foods", []):
                nutrition = self._parse_usda_nutrition(food)
                if nutrition:
                    results.append(nutrition)
            
            return results
            
        except Exception as e:
            logger.error(f"USDA API error: {e}")
            return []
    
    async def _search_edamam(self, query: str, limit: int) -> List[NutritionSearchResult]:
        """Search Edamam Food Database"""
        if not self.edamam_app_id or not self.edamam_app_key:
            return []
        
        try:
            url = "https://api.edamam.com/api/food-database/v2/parser"
            params = {
                "ingr": query,
                "app_id": self.edamam_app_id,
                "app_key": self.edamam_app_key,
                "limit": limit
            }
            
            response = await self.client.get(url, params=params)
            response.raise_for_status()
            data = response.json()
            
            results = []
            for hint in data.get("hints", []):
                nutrition = self._parse_edamam_nutrition(hint)
                if nutrition:
                    results.append(nutrition)
            
            return results
            
        except Exception as e:
            logger.error(f"Edamam API error: {e}")
            return []
    
    async def _search_openfoodfacts(self, query: str, limit: int) -> List[NutritionSearchResult]:
        """Search Open Food Facts"""
        try:
            url = "https://world.openfoodfacts.org/cgi/search.pl"
            params = {
                "search_terms": query,
                "search_simple": 1,
                "action": "process",
                "json": 1,
                "page_size": limit
            }
            
            response = await self.client.get(url, params=params)
            response.raise_for_status()
            data = response.json()
            
            results = []
            for product in data.get("products", []):
                nutrition = self._parse_openfoodfacts_nutrition(product)
                if nutrition:
                    results.append(nutrition)
            
            return results
            
        except Exception as e:
            logger.error(f"Open Food Facts API error: {e}")
            return []
    
    async def _lookup_barcode_openfoodfacts(self, barcode: str) -> Optional[BarcodeResult]:
        """Look up barcode in Open Food Facts"""
        try:
            url = f"https://world.openfoodfacts.org/api/v0/product/{barcode}.json"
            
            response = await self.client.get(url)
            response.raise_for_status()
            data = response.json()
            
            if data.get("status") != 1:
                return None
            
            product = data.get("product", {})
            nutrition = self._parse_openfoodfacts_nutrition(product)
            
            if not nutrition:
                return None
            
            return BarcodeResult(
                barcode=barcode,
                product_name=product.get("product_name", "Unknown Product"),
                brand=product.get("brands", "").split(",")[0].strip() or None,
                nutrition=nutrition,
                image_url=product.get("image_url")
            )
            
        except Exception as e:
            logger.error(f"Open Food Facts barcode lookup error: {e}")
            return None
    
    async def _lookup_barcode_edamam(self, barcode: str) -> Optional[BarcodeResult]:
        """Look up barcode in Edamam (if UPC API is available)"""
        # This would require Edamam's UPC API which is a paid feature
        # Implementation would be similar to other Edamam calls
        return None
    
    def _parse_usda_nutrition(self, food_data: Dict[str, Any]) -> Optional[NutritionSearchResult]:
        """Parse USDA food data into standardized format"""
        try:
            nutrients = {n["nutrientId"]: n["value"] for n in food_data.get("foodNutrients", [])}
            
            # USDA nutrient IDs
            calories = nutrients.get(1008, 0)  # Energy
            protein = nutrients.get(1003, 0)   # Protein
            carbs = nutrients.get(1005, 0)     # Carbohydrates
            fat = nutrients.get(1004, 0)       # Total lipid (fat)
            fiber = nutrients.get(1079)        # Fiber, total dietary
            sugar = nutrients.get(2000)        # Sugars, total
            
            return NutritionSearchResult(
                food_id=str(food_data["fdcId"]),
                name=food_data["description"],
                brand=food_data.get("brandOwner"),
                calories_per_100g=calories,
                protein_per_100g=protein,
                carbs_per_100g=carbs,
                fat_per_100g=fat,
                fiber_per_100g=fiber,
                sugar_per_100g=sugar,
                source="usda"
            )
            
        except Exception as e:
            logger.error(f"Error parsing USDA nutrition: {e}")
            return None
    
    def _parse_edamam_nutrition(self, hint_data: Dict[str, Any]) -> Optional[NutritionSearchResult]:
        """Parse Edamam food data into standardized format"""
        try:
            food = hint_data["food"]
            nutrients = food.get("nutrients", {})
            
            return NutritionSearchResult(
                food_id=food["foodId"],
                name=food["label"],
                brand=food.get("brand"),
                calories_per_100g=nutrients.get("ENERC_KCAL", 0),
                protein_per_100g=nutrients.get("PROCNT", 0),
                carbs_per_100g=nutrients.get("CHOCDF", 0),
                fat_per_100g=nutrients.get("FAT", 0),
                fiber_per_100g=nutrients.get("FIBTG"),
                sugar_per_100g=nutrients.get("SUGAR"),
                source="edamam"
            )
            
        except Exception as e:
            logger.error(f"Error parsing Edamam nutrition: {e}")
            return None
    
    def _parse_openfoodfacts_nutrition(self, product_data: Dict[str, Any]) -> Optional[NutritionSearchResult]:
        """Parse Open Food Facts data into standardized format"""
        try:
            nutriments = product_data.get("nutriments", {})
            
            # Open Food Facts uses per 100g values
            calories = nutriments.get("energy-kcal_100g", 0)
            protein = nutriments.get("proteins_100g", 0)
            carbs = nutriments.get("carbohydrates_100g", 0)
            fat = nutriments.get("fat_100g", 0)
            fiber = nutriments.get("fiber_100g")
            sugar = nutriments.get("sugars_100g")
            
            return NutritionSearchResult(
                food_id=product_data.get("_id", product_data.get("code", "")),
                name=product_data.get("product_name", "Unknown Product"),
                brand=product_data.get("brands", "").split(",")[0].strip() or None,
                calories_per_100g=calories,
                protein_per_100g=protein,
                carbs_per_100g=carbs,
                fat_per_100g=fat,
                fiber_per_100g=fiber,
                sugar_per_100g=sugar,
                source="openfoodfacts"
            )
            
        except Exception as e:
            logger.error(f"Error parsing Open Food Facts nutrition: {e}")
            return None
    
    async def close(self):
        """Close HTTP client"""
        await self.client.aclose()