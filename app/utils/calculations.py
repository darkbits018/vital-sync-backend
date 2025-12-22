"""
Utility functions for health and fitness calculations
"""
from typing import Dict, Any
import math

from app.models.user import User, GenderEnum, GoalEnum, ActivityLevelEnum


class MacroCalculator:
    """Calculator for BMR, TDEE, and macro targets"""
    
    def calculate_bmr(self, user: User) -> float:
        """
        Calculate Basal Metabolic Rate using Mifflin-St Jeor equation
        
        Args:
            user: User model instance
            
        Returns:
            BMR in calories per day
        """
        if user.gender == GenderEnum.male:
            bmr = 10 * user.weight + 6.25 * user.height - 5 * user.age + 5
        else:
            bmr = 10 * user.weight + 6.25 * user.height - 5 * user.age - 161
        
        return max(bmr, 1200)  # Minimum BMR for safety
    
    def calculate_tdee(self, bmr: float, activity_level: ActivityLevelEnum) -> float:
        """
        Calculate Total Daily Energy Expenditure
        
        Args:
            bmr: Basal Metabolic Rate
            activity_level: User's activity level
            
        Returns:
            TDEE in calories per day
        """
        multipliers = {
            ActivityLevelEnum.sedentary: 1.2,
            ActivityLevelEnum.light: 1.375,
            ActivityLevelEnum.moderate: 1.55,
            ActivityLevelEnum.active: 1.725,
            ActivityLevelEnum.very_active: 1.9
        }
        
        return bmr * multipliers.get(activity_level, 1.2)
    
    def calculate_goal_macros(self, tdee: float, goal: GoalEnum) -> Dict[str, float]:
        """
        Calculate macro targets based on TDEE and goal
        
        Args:
            tdee: Total Daily Energy Expenditure
            goal: User's fitness goal
            
        Returns:
            Dictionary with macro targets
        """
        # Adjust calories based on goal
        calorie_adjustments = {
            GoalEnum.lose_weight: -500,  # 1 lb per week
            GoalEnum.gain_weight: 300,   # Moderate surplus
            GoalEnum.maintain: 0,
            GoalEnum.build_muscle: 200   # Slight surplus
        }
        
        target_calories = tdee + calorie_adjustments.get(goal, 0)
        target_calories = max(target_calories, 1200)  # Minimum for safety
        
        # Calculate macros based on goal
        if goal == GoalEnum.lose_weight:
            # Higher protein for muscle preservation
            protein_ratio = 0.30
            fat_ratio = 0.25
            carb_ratio = 0.45
        elif goal == GoalEnum.gain_weight:
            # Balanced for weight gain
            protein_ratio = 0.25
            fat_ratio = 0.30
            carb_ratio = 0.45
        elif goal == GoalEnum.build_muscle:
            # High protein for muscle building
            protein_ratio = 0.30
            fat_ratio = 0.25
            carb_ratio = 0.45
        else:  # maintain
            # Balanced maintenance
            protein_ratio = 0.25
            fat_ratio = 0.30
            carb_ratio = 0.45
        
        # Calculate grams (4 cal/g for protein and carbs, 9 cal/g for fat)
        protein_grams = (target_calories * protein_ratio) / 4
        fat_grams = (target_calories * fat_ratio) / 9
        carb_grams = (target_calories * carb_ratio) / 4
        
        # Calculate fiber and sugar recommendations
        fiber_grams = max(25, target_calories / 80)  # ~25-35g based on calories
        sugar_grams = min(50, target_calories * 0.10 / 4)  # Max 10% of calories
        
        return {
            "calories": round(target_calories),
            "protein": round(protein_grams),
            "carbs": round(carb_grams),
            "fat": round(fat_grams),
            "fiber": round(fiber_grams),
            "sugar": round(sugar_grams)
        }
    
    def calculate_ideal_weight_range(self, height_cm: int, gender: GenderEnum) -> Dict[str, float]:
        """
        Calculate ideal weight range using BMI
        
        Args:
            height_cm: Height in centimeters
            gender: User's gender
            
        Returns:
            Dictionary with weight range
        """
        height_m = height_cm / 100
        
        # Healthy BMI range: 18.5 - 24.9
        min_weight = 18.5 * (height_m ** 2)
        max_weight = 24.9 * (height_m ** 2)
        
        # Adjust slightly for gender
        if gender == GenderEnum.male:
            min_weight *= 1.05
            max_weight *= 1.05
        
        return {
            "min_weight": round(min_weight, 1),
            "max_weight": round(max_weight, 1),
            "ideal_weight": round((min_weight + max_weight) / 2, 1)
        }
    
    def calculate_bmi(self, weight_kg: float, height_cm: int) -> Dict[str, Any]:
        """
        Calculate Body Mass Index
        
        Args:
            weight_kg: Weight in kilograms
            height_cm: Height in centimeters
            
        Returns:
            Dictionary with BMI info
        """
        height_m = height_cm / 100
        bmi = weight_kg / (height_m ** 2)
        
        # BMI categories
        if bmi < 18.5:
            category = "Underweight"
        elif bmi < 25:
            category = "Normal weight"
        elif bmi < 30:
            category = "Overweight"
        else:
            category = "Obese"
        
        return {
            "bmi": round(bmi, 1),
            "category": category
        }
    
    def calculate_body_fat_estimate(self, user: User) -> Dict[str, Any]:
        """
        Estimate body fat percentage using BMI method (rough estimate)
        
        Args:
            user: User model instance
            
        Returns:
            Dictionary with body fat estimate
        """
        bmi_data = self.calculate_bmi(user.weight, user.height)
        bmi = bmi_data["bmi"]
        
        # Rough body fat estimation formulas
        if user.gender == GenderEnum.male:
            body_fat = (1.20 * bmi) + (0.23 * user.age) - 16.2
        else:
            body_fat = (1.20 * bmi) + (0.23 * user.age) - 5.4
        
        # Clamp to reasonable range
        body_fat = max(5, min(body_fat, 50))
        
        return {
            "estimated_body_fat_percentage": round(body_fat, 1),
            "note": "This is a rough estimate. For accurate measurement, use DEXA scan or other professional methods."
        }
    
    def calculate_water_intake_recommendation(self, user: User) -> Dict[str, Any]:
        """
        Calculate daily water intake recommendation
        
        Args:
            user: User model instance
            
        Returns:
            Dictionary with water intake recommendation
        """
        # Base recommendation: 35ml per kg of body weight
        base_water = user.weight * 35
        
        # Adjust for activity level
        activity_multipliers = {
            ActivityLevelEnum.sedentary: 1.0,
            ActivityLevelEnum.light: 1.1,
            ActivityLevelEnum.moderate: 1.2,
            ActivityLevelEnum.active: 1.3,
            ActivityLevelEnum.very_active: 1.4
        }
        
        recommended_ml = base_water * activity_multipliers.get(user.activity_level, 1.0)
        recommended_liters = recommended_ml / 1000
        recommended_cups = recommended_ml / 240  # 8oz cups
        
        return {
            "daily_water_ml": round(recommended_ml),
            "daily_water_liters": round(recommended_liters, 1),
            "daily_water_cups": round(recommended_cups, 1)
        }