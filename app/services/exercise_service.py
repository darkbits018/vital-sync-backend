"""
Exercise search and database service
"""
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session

from app.schemas.workout import ExerciseSearchResult, ExerciseSearchResponse


class ExerciseService:
    """Service for exercise database and search functionality"""
    
    def __init__(self, db: Session):
        self.db = db
        # In a real implementation, this would be a proper database
        # For now, we'll use a static exercise database
        self.exercise_database = self._get_exercise_database()
    
    def _get_exercise_database(self) -> List[Dict[str, Any]]:
        """Static exercise database - in production this would be from a real database"""
        return [
            {
                "name": "Push-ups",
                "category": "Chest",
                "muscle_groups": ["Chest", "Triceps", "Shoulders"],
                "equipment": "Bodyweight",
                "difficulty": "beginner",
                "instructions": "Start in plank position, lower body to ground, push back up",
                "image_url": None
            },
            {
                "name": "Squats",
                "category": "Legs",
                "muscle_groups": ["Quadriceps", "Glutes", "Hamstrings"],
                "equipment": "Bodyweight",
                "difficulty": "beginner",
                "instructions": "Stand with feet shoulder-width apart, lower hips back and down",
                "image_url": None
            },
            {
                "name": "Bench Press",
                "category": "Chest",
                "muscle_groups": ["Chest", "Triceps", "Shoulders"],
                "equipment": "Barbell",
                "difficulty": "intermediate",
                "instructions": "Lie on bench, lower barbell to chest, press up",
                "image_url": None
            },
            {
                "name": "Deadlift",
                "category": "Back",
                "muscle_groups": ["Back", "Glutes", "Hamstrings"],
                "equipment": "Barbell",
                "difficulty": "intermediate",
                "instructions": "Stand with feet hip-width apart, lift barbell from ground",
                "image_url": None
            },
            {
                "name": "Pull-ups",
                "category": "Back",
                "muscle_groups": ["Back", "Biceps"],
                "equipment": "Pull-up bar",
                "difficulty": "intermediate",
                "instructions": "Hang from bar, pull body up until chin over bar",
                "image_url": None
            },
            {
                "name": "Plank",
                "category": "Core",
                "muscle_groups": ["Core", "Shoulders"],
                "equipment": "Bodyweight",
                "difficulty": "beginner",
                "instructions": "Hold body in straight line from head to heels",
                "image_url": None
            },
            {
                "name": "Bicep Curls",
                "category": "Arms",
                "muscle_groups": ["Biceps"],
                "equipment": "Dumbbells",
                "difficulty": "beginner",
                "instructions": "Hold dumbbells, curl weights up to shoulders",
                "image_url": None
            },
            {
                "name": "Shoulder Press",
                "category": "Shoulders",
                "muscle_groups": ["Shoulders", "Triceps"],
                "equipment": "Dumbbells",
                "difficulty": "beginner",
                "instructions": "Press dumbbells overhead from shoulder height",
                "image_url": None
            },
            {
                "name": "Lunges",
                "category": "Legs",
                "muscle_groups": ["Quadriceps", "Glutes", "Hamstrings"],
                "equipment": "Bodyweight",
                "difficulty": "beginner",
                "instructions": "Step forward, lower back knee toward ground",
                "image_url": None
            },
            {
                "name": "Burpees",
                "category": "Full Body",
                "muscle_groups": ["Full Body"],
                "equipment": "Bodyweight",
                "difficulty": "advanced",
                "instructions": "Squat, jump back to plank, push-up, jump forward, jump up",
                "image_url": None
            },
            {
                "name": "Mountain Climbers",
                "category": "Cardio",
                "muscle_groups": ["Core", "Legs"],
                "equipment": "Bodyweight",
                "difficulty": "intermediate",
                "instructions": "Start in plank, alternate bringing knees to chest",
                "image_url": None
            },
            {
                "name": "Tricep Dips",
                "category": "Arms",
                "muscle_groups": ["Triceps"],
                "equipment": "Bench",
                "difficulty": "beginner",
                "instructions": "Sit on bench edge, lower body by bending arms",
                "image_url": None
            },
            {
                "name": "Russian Twists",
                "category": "Core",
                "muscle_groups": ["Core", "Obliques"],
                "equipment": "Bodyweight",
                "difficulty": "beginner",
                "instructions": "Sit with knees bent, rotate torso side to side",
                "image_url": None
            },
            {
                "name": "Leg Press",
                "category": "Legs",
                "muscle_groups": ["Quadriceps", "Glutes"],
                "equipment": "Machine",
                "difficulty": "beginner",
                "instructions": "Sit in machine, press weight with legs",
                "image_url": None
            },
            {
                "name": "Lat Pulldown",
                "category": "Back",
                "muscle_groups": ["Back", "Biceps"],
                "equipment": "Machine",
                "difficulty": "beginner",
                "instructions": "Pull bar down to chest while seated",
                "image_url": None
            }
        ]
    
    async def search_exercises(
        self,
        query: Optional[str] = None,
        category: Optional[str] = None,
        muscle_group: Optional[str] = None,
        equipment: Optional[str] = None,
        difficulty: Optional[str] = None,
        limit: int = 20
    ) -> ExerciseSearchResponse:
        """Search exercises with various filters"""
        
        exercises = self.exercise_database.copy()
        
        # Apply filters
        if query:
            query_lower = query.lower()
            exercises = [
                ex for ex in exercises 
                if query_lower in ex["name"].lower() or 
                   any(query_lower in mg.lower() for mg in ex["muscle_groups"])
            ]
        
        if category:
            exercises = [ex for ex in exercises if ex["category"].lower() == category.lower()]
        
        if muscle_group:
            exercises = [
                ex for ex in exercises 
                if any(mg.lower() == muscle_group.lower() for mg in ex["muscle_groups"])
            ]
        
        if equipment:
            exercises = [ex for ex in exercises if ex["equipment"].lower() == equipment.lower()]
        
        if difficulty:
            exercises = [ex for ex in exercises if ex["difficulty"].lower() == difficulty.lower()]
        
        # Limit results
        total = len(exercises)
        exercises = exercises[:limit]
        
        # Convert to response format
        exercise_results = [
            ExerciseSearchResult(
                name=ex["name"],
                category=ex["category"],
                muscle_groups=ex["muscle_groups"],
                equipment=ex["equipment"],
                difficulty=ex["difficulty"],
                instructions=ex["instructions"],
                image_url=ex["image_url"]
            )
            for ex in exercises
        ]
        
        return ExerciseSearchResponse(
            exercises=exercise_results,
            total=total
        )
    
    async def get_exercise_categories(self) -> List[str]:
        """Get all available exercise categories"""
        categories = set(ex["category"] for ex in self.exercise_database)
        return sorted(list(categories))
    
    async def get_muscle_groups(self) -> List[str]:
        """Get all available muscle groups"""
        muscle_groups = set()
        for ex in self.exercise_database:
            muscle_groups.update(ex["muscle_groups"])
        return sorted(list(muscle_groups))
    
    async def get_equipment_types(self) -> List[str]:
        """Get all available equipment types"""
        equipment = set(ex["equipment"] for ex in self.exercise_database)
        return sorted(list(equipment))