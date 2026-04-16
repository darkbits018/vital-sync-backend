"""Smart exercise parsing with workout intelligence"""
import re
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum


class WorkoutType(Enum):
    STRENGTH = "strength"
    CARDIO = "cardio"
    FLEXIBILITY = "flexibility"
    SPORTS = "sports"
    MIXED = "mixed"


class MuscleGroup(Enum):
    CHEST = "chest"
    BACK = "back"
    SHOULDERS = "shoulders"
    ARMS = "arms"
    LEGS = "legs"
    CORE = "core"
    FULL_BODY = "full_body"


@dataclass
class ParsedExercise:
    """Parsed exercise with estimated details"""
    name: str
    muscle_groups: List[MuscleGroup]
    exercise_type: str  # compound, isolation, cardio
    estimated_sets: int
    estimated_reps: int
    estimated_weight: Optional[float]
    estimated_duration: Optional[int]  # in seconds
    rest_seconds: int
    calories_per_set: float
    difficulty_level: str  # beginner, intermediate, advanced
    equipment_needed: List[str]
    form_notes: str
    confidence: float


@dataclass
class ParsedWorkout:
    """Complete parsed workout session"""
    description: str
    workout_type: WorkoutType
    primary_muscle_groups: List[MuscleGroup]
    exercises: List[ParsedExercise]
    estimated_duration: int  # total minutes
    estimated_calories: int
    intensity_level: str  # low, moderate, high
    missing_info: List[str]
    follow_up_questions: List[str]
    confidence: float


class ExerciseIntelligenceParser:
    """Intelligent exercise parsing with workout knowledge"""
    
    def __init__(self):
        self.exercise_db = ExerciseDatabase()
        self.workout_analyzer = WorkoutAnalyzer()
    
    def parse_workout_description(self, description: str) -> ParsedWorkout:
        """Parse natural language workout description"""
        
        # Determine workout type
        workout_type = self._determine_workout_type(description)
        
        # Extract exercises
        exercises = self._extract_exercises(description)
        
        # Determine primary muscle groups
        primary_muscle_groups = self._determine_primary_muscle_groups(exercises)
        
        # Calculate totals
        total_duration = sum(ex.estimated_sets * (ex.estimated_reps * 3 + ex.rest_seconds) / 60 
                           for ex in exercises if ex.estimated_reps > 0)
        total_duration += sum(ex.estimated_duration / 60 for ex in exercises if ex.estimated_duration)
        total_duration = max(int(total_duration), 30)  # Minimum 30 minutes
        
        total_calories = sum(ex.estimated_sets * ex.calories_per_set for ex in exercises)
        
        # Determine intensity
        intensity_level = self._determine_intensity(exercises, description)
        
        # Identify missing information
        missing_info = self._identify_missing_info(description, exercises)
        
        # Generate follow-up questions
        follow_up_questions = self._generate_follow_up_questions(exercises, missing_info)
        
        # Calculate confidence
        confidence = sum(ex.confidence for ex in exercises) / len(exercises) if exercises else 0.5
        
        return ParsedWorkout(
            description=description,
            workout_type=workout_type,
            primary_muscle_groups=primary_muscle_groups,
            exercises=exercises,
            estimated_duration=total_duration,
            estimated_calories=int(total_calories),
            intensity_level=intensity_level,
            missing_info=missing_info,
            follow_up_questions=follow_up_questions,
            confidence=confidence
        )
    
    def _determine_workout_type(self, description: str) -> WorkoutType:
        """Determine the type of workout from description"""
        desc_lower = description.lower()
        
        # Cardio indicators
        cardio_keywords = ["cardio", "running", "jogging", "cycling", "swimming", "treadmill", "bike", "elliptical"]
        if any(keyword in desc_lower for keyword in cardio_keywords):
            return WorkoutType.CARDIO
        
        # Strength indicators
        strength_keywords = ["weights", "lifting", "squat", "deadlift", "bench", "press", "curl", "row"]
        if any(keyword in desc_lower for keyword in strength_keywords):
            return WorkoutType.STRENGTH
        
        # Flexibility indicators
        flexibility_keywords = ["yoga", "stretching", "pilates", "flexibility"]
        if any(keyword in desc_lower for keyword in flexibility_keywords):
            return WorkoutType.FLEXIBILITY
        
        # Sports indicators
        sports_keywords = ["basketball", "soccer", "tennis", "volleyball", "football"]
        if any(keyword in desc_lower for keyword in sports_keywords):
            return WorkoutType.SPORTS
        
        # Default to strength if exercises are mentioned
        exercise_keywords = ["workout", "exercise", "training", "session"]
        if any(keyword in desc_lower for keyword in exercise_keywords):
            return WorkoutType.STRENGTH
        
        return WorkoutType.MIXED
    
    def _extract_exercises(self, description: str) -> List[ParsedExercise]:
        """Extract and parse individual exercises"""
        exercises = []
        
        # Common exercise patterns
        exercise_patterns = [
            r'(\d+)\s*x\s*(\d+)\s+([^,\n]+)',  # 3x10 squats
            r'(\d+)\s+sets?\s+of\s+(\d+)\s+([^,\n]+)',  # 3 sets of 10 squats
            r'(\d+)\s+([^,\n]+)',  # Just exercise name with number
        ]
        
        # Split description into potential exercise mentions
        parts = re.split(r'[,\n]|\s+and\s+', description)
        
        for part in parts:
            part = part.strip()
            if not part:
                continue
            
            # Try pattern matching first
            exercise = self._parse_exercise_with_pattern(part)
            if exercise:
                exercises.append(exercise)
                continue
            
            # Try exercise name recognition
            exercise = self._parse_exercise_by_name(part)
            if exercise:
                exercises.append(exercise)
        
        return exercises
    
    def _parse_exercise_with_pattern(self, text: str) -> Optional[ParsedExercise]:
        """Parse exercise using regex patterns"""
        patterns = [
            r'(\d+)\s*x\s*(\d+)\s+(.+)',  # 3x10 squats
            r'(\d+)\s+sets?\s+of\s+(\d+)\s+(.+)',  # 3 sets of 10 squats
        ]
        
        for pattern in patterns:
            match = re.match(pattern, text.strip(), re.IGNORECASE)
            if match:
                sets, reps, exercise_name = match.groups()
                exercise_data = self.exercise_db.get_exercise_data(exercise_name.strip())
                
                if exercise_data:
                    return ParsedExercise(
                        name=exercise_data["name"],
                        muscle_groups=exercise_data["muscle_groups"],
                        exercise_type=exercise_data["type"],
                        estimated_sets=int(sets),
                        estimated_reps=int(reps),
                        estimated_weight=None,  # Will ask in follow-up
                        estimated_duration=None,
                        rest_seconds=exercise_data["rest_seconds"],
                        calories_per_set=exercise_data["calories_per_set"],
                        difficulty_level=exercise_data["difficulty"],
                        equipment_needed=exercise_data["equipment"],
                        form_notes=exercise_data["form_notes"],
                        confidence=0.9
                    )
        
        return None
    
    def _parse_exercise_by_name(self, text: str) -> Optional[ParsedExercise]:
        """Parse exercise by recognizing exercise names"""
        exercise_data = self.exercise_db.get_exercise_data(text)
        
        if exercise_data:
            return ParsedExercise(
                name=exercise_data["name"],
                muscle_groups=exercise_data["muscle_groups"],
                exercise_type=exercise_data["type"],
                estimated_sets=exercise_data["default_sets"],
                estimated_reps=exercise_data["default_reps"],
                estimated_weight=None,
                estimated_duration=exercise_data.get("duration"),
                rest_seconds=exercise_data["rest_seconds"],
                calories_per_set=exercise_data["calories_per_set"],
                difficulty_level=exercise_data["difficulty"],
                equipment_needed=exercise_data["equipment"],
                form_notes=exercise_data["form_notes"],
                confidence=0.7  # Lower confidence since no specific sets/reps given
            )
        
        return None
    
    def _determine_primary_muscle_groups(self, exercises: List[ParsedExercise]) -> List[MuscleGroup]:
        """Determine primary muscle groups worked"""
        muscle_group_count = {}
        
        for exercise in exercises:
            for muscle_group in exercise.muscle_groups:
                muscle_group_count[muscle_group] = muscle_group_count.get(muscle_group, 0) + 1
        
        # Return muscle groups worked by multiple exercises or most frequently
        primary_groups = []
        max_count = max(muscle_group_count.values()) if muscle_group_count else 0
        
        for muscle_group, count in muscle_group_count.items():
            if count >= max_count * 0.7:  # At least 70% of max frequency
                primary_groups.append(muscle_group)
        
        return primary_groups or [MuscleGroup.FULL_BODY]
    
    def _determine_intensity(self, exercises: List[ParsedExercise], description: str) -> str:
        """Determine workout intensity level"""
        desc_lower = description.lower()
        
        # High intensity indicators
        high_intensity_words = ["intense", "hard", "heavy", "max", "brutal", "killer", "crushing"]
        if any(word in desc_lower for word in high_intensity_words):
            return "high"
        
        # Low intensity indicators
        low_intensity_words = ["light", "easy", "gentle", "recovery", "warm", "cool"]
        if any(word in desc_lower for word in low_intensity_words):
            return "low"
        
        # Calculate based on exercises
        if exercises:
            avg_difficulty = sum(1 if ex.difficulty_level == "beginner" else 
                               2 if ex.difficulty_level == "intermediate" else 3 
                               for ex in exercises) / len(exercises)
            
            if avg_difficulty >= 2.5:
                return "high"
            elif avg_difficulty <= 1.5:
                return "low"
        
        return "moderate"
    
    def _identify_missing_info(self, description: str, exercises: List[ParsedExercise]) -> List[str]:
        """Identify missing information for better tracking"""
        missing = []
        
        # Check for exercises without sets/reps
        for exercise in exercises:
            if exercise.estimated_sets == 0 or exercise.estimated_reps == 0:
                missing.append(f"sets_reps_for_{exercise.name}")
            
            if exercise.estimated_weight is None and exercise.exercise_type in ["compound", "isolation"]:
                missing.append(f"weight_for_{exercise.name}")
        
        # Check for vague descriptions
        vague_terms = ["some", "few", "several", "bunch"]
        if any(term in description.lower() for term in vague_terms):
            missing.append("specific_exercise_details")
        
        # Check for duration if cardio
        if "cardio" in description.lower() and "minutes" not in description.lower():
            missing.append("cardio_duration")
        
        return missing
    
    def _generate_follow_up_questions(self, exercises: List[ParsedExercise], missing_info: List[str]) -> List[str]:
        """Generate intelligent follow-up questions"""
        questions = []
        
        # Weight questions for strength exercises
        strength_exercises = [ex for ex in exercises if ex.exercise_type in ["compound", "isolation"] and ex.estimated_weight is None]
        if strength_exercises:
            ex = strength_exercises[0]  # Ask about first one
            questions.append(f"What weight did you use for {ex.name}? (e.g., '135 lbs' or 'bodyweight')")
        
        # Sets/reps questions
        unclear_exercises = [ex for ex in exercises if ex.confidence < 0.8]
        if unclear_exercises:
            ex = unclear_exercises[0]
            questions.append(f"How many sets and reps did you do for {ex.name}?")
        
        # Duration questions for cardio
        if any("cardio_duration" in info for info in missing_info):
            questions.append("How long was your cardio session?")
        
        # General workout feel
        if len(exercises) > 2:
            questions.append("How did the workout feel overall - easy, moderate, or challenging?")
        
        return questions[:2]  # Limit to 2 questions to avoid overwhelming


class ExerciseDatabase:
    """Database of exercises with detailed information"""
    
    def __init__(self):
        self.exercises = self._load_exercise_database()
    
    def get_exercise_data(self, exercise_name: str) -> Optional[Dict]:
        """Get exercise data by name"""
        exercise_name_lower = exercise_name.lower().strip()
        
        # Direct match
        if exercise_name_lower in self.exercises:
            return self.exercises[exercise_name_lower]
        
        # Partial match
        for key, value in self.exercises.items():
            if exercise_name_lower in key or any(word in exercise_name_lower for word in key.split()):
                return value
        
        return None
    
    def _load_exercise_database(self) -> Dict:
        """Load comprehensive exercise database"""
        return {
            # Leg exercises
            "squats": {
                "name": "Squats",
                "muscle_groups": [MuscleGroup.LEGS],
                "type": "compound",
                "default_sets": 3,
                "default_reps": 10,
                "rest_seconds": 90,
                "calories_per_set": 8,
                "difficulty": "intermediate",
                "equipment": ["barbell", "bodyweight"],
                "form_notes": "Keep chest up, knees track over toes, full depth"
            },
            "weighted squats": {
                "name": "Weighted Squats",
                "muscle_groups": [MuscleGroup.LEGS],
                "type": "compound",
                "default_sets": 3,
                "default_reps": 8,
                "rest_seconds": 120,
                "calories_per_set": 12,
                "difficulty": "intermediate",
                "equipment": ["barbell", "dumbbells"],
                "form_notes": "Maintain proper squat form with added weight"
            },
            "lunges": {
                "name": "Lunges",
                "muscle_groups": [MuscleGroup.LEGS],
                "type": "compound",
                "default_sets": 3,
                "default_reps": 12,
                "rest_seconds": 60,
                "calories_per_set": 6,
                "difficulty": "beginner",
                "equipment": ["bodyweight", "dumbbells"],
                "form_notes": "Step forward, lower back knee, keep front knee over ankle"
            },
            "hamstring curls": {
                "name": "Hamstring Curls",
                "muscle_groups": [MuscleGroup.LEGS],
                "type": "isolation",
                "default_sets": 3,
                "default_reps": 12,
                "rest_seconds": 60,
                "calories_per_set": 4,
                "difficulty": "beginner",
                "equipment": ["machine", "dumbbells"],
                "form_notes": "Control the weight, focus on hamstring contraction"
            },
            "calf raises": {
                "name": "Calf Raises",
                "muscle_groups": [MuscleGroup.LEGS],
                "type": "isolation",
                "default_sets": 3,
                "default_reps": 15,
                "rest_seconds": 45,
                "calories_per_set": 3,
                "difficulty": "beginner",
                "equipment": ["bodyweight", "dumbbells"],
                "form_notes": "Rise up on toes, pause at top, control descent"
            },
            "deadlifts": {
                "name": "Deadlifts",
                "muscle_groups": [MuscleGroup.LEGS, MuscleGroup.BACK],
                "type": "compound",
                "default_sets": 3,
                "default_reps": 5,
                "rest_seconds": 180,
                "calories_per_set": 15,
                "difficulty": "advanced",
                "equipment": ["barbell"],
                "form_notes": "Keep bar close to body, straight back, drive through heels"
            },
            
            # Chest exercises
            "bench press": {
                "name": "Bench Press",
                "muscle_groups": [MuscleGroup.CHEST, MuscleGroup.ARMS],
                "type": "compound",
                "default_sets": 3,
                "default_reps": 8,
                "rest_seconds": 120,
                "calories_per_set": 10,
                "difficulty": "intermediate",
                "equipment": ["barbell", "bench"],
                "form_notes": "Control descent, pause at chest, drive up powerfully"
            },
            "push ups": {
                "name": "Push-ups",
                "muscle_groups": [MuscleGroup.CHEST, MuscleGroup.ARMS],
                "type": "compound",
                "default_sets": 3,
                "default_reps": 15,
                "rest_seconds": 60,
                "calories_per_set": 5,
                "difficulty": "beginner",
                "equipment": ["bodyweight"],
                "form_notes": "Straight line from head to heels, full range of motion"
            },
            "chest flyes": {
                "name": "Chest Flyes",
                "muscle_groups": [MuscleGroup.CHEST],
                "type": "isolation",
                "default_sets": 3,
                "default_reps": 12,
                "rest_seconds": 60,
                "calories_per_set": 6,
                "difficulty": "intermediate",
                "equipment": ["dumbbells", "cables"],
                "form_notes": "Wide arc motion, squeeze chest at top"
            },
            
            # Back exercises
            "pull ups": {
                "name": "Pull-ups",
                "muscle_groups": [MuscleGroup.BACK, MuscleGroup.ARMS],
                "type": "compound",
                "default_sets": 3,
                "default_reps": 8,
                "rest_seconds": 90,
                "calories_per_set": 8,
                "difficulty": "intermediate",
                "equipment": ["pull-up bar"],
                "form_notes": "Full hang to chin over bar, control descent"
            },
            "rows": {
                "name": "Rows",
                "muscle_groups": [MuscleGroup.BACK],
                "type": "compound",
                "default_sets": 3,
                "default_reps": 10,
                "rest_seconds": 90,
                "calories_per_set": 7,
                "difficulty": "intermediate",
                "equipment": ["barbell", "dumbbells", "cables"],
                "form_notes": "Pull to lower chest, squeeze shoulder blades"
            },
            "lat pulldowns": {
                "name": "Lat Pulldowns",
                "muscle_groups": [MuscleGroup.BACK],
                "type": "compound",
                "default_sets": 3,
                "default_reps": 10,
                "rest_seconds": 75,
                "calories_per_set": 6,
                "difficulty": "beginner",
                "equipment": ["cable machine"],
                "form_notes": "Pull to upper chest, lean back slightly"
            },
            
            # Shoulder exercises
            "shoulder press": {
                "name": "Shoulder Press",
                "muscle_groups": [MuscleGroup.SHOULDERS, MuscleGroup.ARMS],
                "type": "compound",
                "default_sets": 3,
                "default_reps": 10,
                "rest_seconds": 90,
                "calories_per_set": 7,
                "difficulty": "intermediate",
                "equipment": ["dumbbells", "barbell"],
                "form_notes": "Press straight up, don't arch back excessively"
            },
            "lateral raises": {
                "name": "Lateral Raises",
                "muscle_groups": [MuscleGroup.SHOULDERS],
                "type": "isolation",
                "default_sets": 3,
                "default_reps": 12,
                "rest_seconds": 60,
                "calories_per_set": 4,
                "difficulty": "beginner",
                "equipment": ["dumbbells"],
                "form_notes": "Raise to shoulder height, control descent"
            },
            
            # Arm exercises
            "bicep curls": {
                "name": "Bicep Curls",
                "muscle_groups": [MuscleGroup.ARMS],
                "type": "isolation",
                "default_sets": 3,
                "default_reps": 12,
                "rest_seconds": 60,
                "calories_per_set": 4,
                "difficulty": "beginner",
                "equipment": ["dumbbells", "barbell"],
                "form_notes": "Control the weight, full range of motion"
            },
            "tricep dips": {
                "name": "Tricep Dips",
                "muscle_groups": [MuscleGroup.ARMS],
                "type": "compound",
                "default_sets": 3,
                "default_reps": 10,
                "rest_seconds": 60,
                "calories_per_set": 5,
                "difficulty": "intermediate",
                "equipment": ["bodyweight", "dip bars"],
                "form_notes": "Lower until 90 degrees, press up fully"
            },
            
            # Core exercises
            "planks": {
                "name": "Planks",
                "muscle_groups": [MuscleGroup.CORE],
                "type": "isometric",
                "default_sets": 3,
                "default_reps": 0,
                "duration": 60,  # 60 seconds
                "rest_seconds": 60,
                "calories_per_set": 3,
                "difficulty": "beginner",
                "equipment": ["bodyweight"],
                "form_notes": "Straight line from head to heels, engage core"
            },
            "crunches": {
                "name": "Crunches",
                "muscle_groups": [MuscleGroup.CORE],
                "type": "isolation",
                "default_sets": 3,
                "default_reps": 20,
                "rest_seconds": 45,
                "calories_per_set": 3,
                "difficulty": "beginner",
                "equipment": ["bodyweight"],
                "form_notes": "Lift shoulders off ground, don't pull on neck"
            },
            
            # Cardio exercises
            "running": {
                "name": "Running",
                "muscle_groups": [MuscleGroup.LEGS, MuscleGroup.FULL_BODY],
                "type": "cardio",
                "default_sets": 1,
                "default_reps": 0,
                "duration": 1800,  # 30 minutes
                "rest_seconds": 0,
                "calories_per_set": 300,
                "difficulty": "intermediate",
                "equipment": ["none"],
                "form_notes": "Maintain steady pace, proper running form"
            },
            "cycling": {
                "name": "Cycling",
                "muscle_groups": [MuscleGroup.LEGS],
                "type": "cardio",
                "default_sets": 1,
                "default_reps": 0,
                "duration": 2400,  # 40 minutes
                "rest_seconds": 0,
                "calories_per_set": 250,
                "difficulty": "beginner",
                "equipment": ["bike"],
                "form_notes": "Maintain steady cadence, proper bike fit"
            }
        }


class WorkoutAnalyzer:
    """Analyze workout patterns and provide insights"""
    
    def analyze_workout_balance(self, exercises: List[ParsedExercise]) -> Dict[str, str]:
        """Analyze if workout is balanced across muscle groups"""
        muscle_group_count = {}
        
        for exercise in exercises:
            for muscle_group in exercise.muscle_groups:
                muscle_group_count[muscle_group] = muscle_group_count.get(muscle_group, 0) + 1
        
        analysis = {}
        
        # Check for imbalances
        if MuscleGroup.CHEST in muscle_group_count and MuscleGroup.BACK not in muscle_group_count:
            analysis["imbalance"] = "Consider adding back exercises to balance chest work"
        
        if len(muscle_group_count) == 1:
            analysis["focus"] = f"Great focus on {list(muscle_group_count.keys())[0].value}"
        elif len(muscle_group_count) >= 4:
            analysis["variety"] = "Excellent full-body workout variety"
        
        return analysis