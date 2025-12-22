"""
Workout service for business logic
"""
from datetime import date, datetime, timedelta
from typing import List, Optional, Tuple, Dict, Any
from uuid import UUID
from sqlalchemy.orm import Session
from sqlalchemy import and_, func, desc, asc

from app.models.workout import Workout, Exercise, Set, WorkoutPreset
from app.schemas.workout import (
    WorkoutCreate, WorkoutUpdate, ExerciseCreate, SetCreate,
    WorkoutPresetCreate, WorkoutPresetUpdate, CreateWorkoutFromPresetRequest,
    WorkoutStats
)


class WorkoutService:
    def __init__(self, db: Session):
        self.db = db

    async def get_workouts(
        self,
        user_id: str,
        date_filter: Optional[date] = None,
        limit: int = 50,
        offset: int = 0
    ) -> Tuple[List[Workout], int]:
        """Get user's workouts with filtering and pagination"""
        query = self.db.query(Workout).filter(Workout.user_id == user_id)
        
        if date_filter:
            query = query.filter(Workout.date == date_filter)
        
        # Get total count
        total = query.count()
        
        # Apply pagination and ordering
        workouts = query.order_by(desc(Workout.date), desc(Workout.created_at))\
                       .offset(offset)\
                       .limit(limit)\
                       .all()
        
        return workouts, total

    async def get_workout_by_id(self, workout_id: str, user_id: str) -> Optional[Workout]:
        """Get specific workout by ID"""
        return self.db.query(Workout)\
                     .filter(and_(Workout.id == workout_id, Workout.user_id == user_id))\
                     .first()

    async def create_workout(self, user_id: str, workout_data: WorkoutCreate) -> Workout:
        """Create a new workout"""
        # Create workout
        workout = Workout(
            user_id=user_id,
            name=workout_data.name.strip(),
            date=workout_data.date,
            duration=workout_data.duration,
            calories=workout_data.calories,
            notes=workout_data.notes.strip() if workout_data.notes else None,
            images=workout_data.images
        )
        
        self.db.add(workout)
        self.db.flush()  # Get workout ID
        
        # Create exercises and sets
        for idx, exercise_data in enumerate(workout_data.exercises):
            exercise = Exercise(
                workout_id=workout.id,
                name=exercise_data.name.strip(),
                rest_time=exercise_data.rest_time,
                notes=exercise_data.notes.strip() if exercise_data.notes else None,
                order_index=idx
            )
            
            self.db.add(exercise)
            self.db.flush()  # Get exercise ID
            
            # Create sets
            for set_idx, set_data in enumerate(exercise_data.sets):
                set_obj = Set(
                    exercise_id=exercise.id,
                    reps=set_data.reps,
                    weight=set_data.weight,
                    completed=set_data.completed,
                    notes=set_data.notes.strip() if set_data.notes else None,
                    order_index=set_idx
                )
                self.db.add(set_obj)
        
        self.db.commit()
        self.db.refresh(workout)
        return workout

    async def update_workout(
        self, 
        workout_id: str, 
        user_id: str, 
        update_data: WorkoutUpdate
    ) -> Optional[Workout]:
        """Update an existing workout"""
        workout = await self.get_workout_by_id(workout_id, user_id)
        if not workout:
            return None
        
        # Update workout fields
        update_dict = update_data.dict(exclude_unset=True)
        
        if 'exercises' in update_dict:
            exercises_data = update_dict.pop('exercises')
            
            # Delete existing exercises and sets (cascade will handle sets)
            self.db.query(Exercise).filter(Exercise.workout_id == workout.id).delete()
            
            # Create new exercises and sets
            for idx, exercise_data in enumerate(exercises_data):
                exercise = Exercise(
                    workout_id=workout.id,
                    name=exercise_data['name'].strip(),
                    rest_time=exercise_data.get('rest_time'),
                    notes=exercise_data.get('notes', '').strip() if exercise_data.get('notes') else None,
                    order_index=idx
                )
                
                self.db.add(exercise)
                self.db.flush()
                
                # Create sets
                for set_idx, set_data in enumerate(exercise_data['sets']):
                    set_obj = Set(
                        exercise_id=exercise.id,
                        reps=set_data['reps'],
                        weight=set_data['weight'],
                        completed=set_data.get('completed', False),
                        notes=set_data.get('notes', '').strip() if set_data.get('notes') else None,
                        order_index=set_idx
                    )
                    self.db.add(set_obj)
        
        # Update other fields
        for field, value in update_dict.items():
            if hasattr(workout, field):
                if isinstance(value, str):
                    value = value.strip()
                setattr(workout, field, value)
        
        workout.updated_at = datetime.utcnow()
        self.db.commit()
        self.db.refresh(workout)
        return workout

    async def delete_workout(self, workout_id: str, user_id: str) -> bool:
        """Delete a workout"""
        workout = await self.get_workout_by_id(workout_id, user_id)
        if not workout:
            return False
        
        self.db.delete(workout)
        self.db.commit()
        return True

    async def get_workouts_by_date(self, user_id: str, target_date: date) -> List[Workout]:
        """Get all workouts for a specific date"""
        return self.db.query(Workout)\
                     .filter(and_(Workout.user_id == user_id, Workout.date == target_date))\
                     .order_by(asc(Workout.created_at))\
                     .all()

    async def get_workout_streak(self, user_id: str) -> Dict[str, int]:
        """Calculate workout streak information"""
        today = date.today()
        
        # Get all workout dates for the user (distinct dates)
        workout_dates = self.db.query(Workout.date)\
                              .filter(Workout.user_id == user_id)\
                              .distinct()\
                              .order_by(desc(Workout.date))\
                              .all()
        
        if not workout_dates:
            return {"current_streak": 0, "longest_streak": 0}
        
        dates = [d[0] for d in workout_dates]
        
        # Calculate current streak
        current_streak = 0
        check_date = today
        
        # Check if there's a workout today or yesterday (to account for different time zones)
        if dates and dates[0] >= today - timedelta(days=1):
            for workout_date in dates:
                if workout_date == check_date or workout_date == check_date - timedelta(days=1):
                    current_streak += 1
                    check_date = workout_date - timedelta(days=1)
                else:
                    break
        
        # Calculate longest streak
        longest_streak = 0
        temp_streak = 1
        
        if len(dates) > 1:
            for i in range(1, len(dates)):
                if dates[i-1] - dates[i] == timedelta(days=1):
                    temp_streak += 1
                else:
                    longest_streak = max(longest_streak, temp_streak)
                    temp_streak = 1
        
        longest_streak = max(longest_streak, temp_streak, current_streak)
        
        return {"current_streak": current_streak, "longest_streak": longest_streak}

    async def get_workout_stats(self, user_id: str, days: int = 30) -> WorkoutStats:
        """Get comprehensive workout statistics"""
        end_date = date.today()
        start_date = end_date - timedelta(days=days)
        
        # Basic workout stats
        workouts = self.db.query(Workout)\
                         .filter(and_(
                             Workout.user_id == user_id,
                             Workout.date >= start_date,
                             Workout.date <= end_date
                         ))\
                         .all()
        
        total_workouts = len(workouts)
        total_duration = sum(w.duration for w in workouts)
        total_calories = sum(w.calories for w in workouts)
        
        avg_duration = total_duration / total_workouts if total_workouts > 0 else 0
        avg_calories = total_calories / total_workouts if total_workouts > 0 else 0
        
        # Streak information
        streak_info = await self.get_workout_streak(user_id)
        
        # This week and month stats
        week_start = end_date - timedelta(days=end_date.weekday())
        month_start = end_date.replace(day=1)
        
        workouts_this_week = self.db.query(Workout)\
                                   .filter(and_(
                                       Workout.user_id == user_id,
                                       Workout.date >= week_start
                                   ))\
                                   .count()
        
        workouts_this_month = self.db.query(Workout)\
                                    .filter(and_(
                                        Workout.user_id == user_id,
                                        Workout.date >= month_start
                                    ))\
                                    .count()
        
        # Favorite exercises (most frequently used)
        exercise_counts = self.db.query(Exercise.name, func.count(Exercise.id).label('count'))\
                                .join(Workout)\
                                .filter(and_(
                                    Workout.user_id == user_id,
                                    Workout.date >= start_date
                                ))\
                                .group_by(Exercise.name)\
                                .order_by(desc('count'))\
                                .limit(5)\
                                .all()
        
        favorite_exercises = [
            {"name": name, "count": count} 
            for name, count in exercise_counts
        ]
        
        return WorkoutStats(
            total_workouts=total_workouts,
            total_duration=total_duration,
            total_calories=total_calories,
            average_duration=round(avg_duration, 1),
            average_calories=round(avg_calories, 1),
            current_streak=streak_info["current_streak"],
            longest_streak=streak_info["longest_streak"],
            workouts_this_week=workouts_this_week,
            workouts_this_month=workouts_this_month,
            favorite_exercises=favorite_exercises
        )

    # Workout Presets
    async def get_workout_presets(
        self,
        user_id: str,
        include_public: bool = True,
        category: Optional[str] = None,
        difficulty: Optional[str] = None,
        limit: int = 50,
        offset: int = 0
    ) -> Tuple[List[WorkoutPreset], int]:
        """Get workout presets with filtering"""
        query = self.db.query(WorkoutPreset)
        
        # Filter by user's presets or public presets
        if include_public:
            query = query.filter(
                (WorkoutPreset.user_id == user_id) | 
                (WorkoutPreset.is_public == True)
            )
        else:
            query = query.filter(WorkoutPreset.user_id == user_id)
        
        if category:
            query = query.filter(WorkoutPreset.category == category)
        
        if difficulty:
            query = query.filter(WorkoutPreset.difficulty_level == difficulty)
        
        total = query.count()
        
        presets = query.order_by(desc(WorkoutPreset.usage_count), desc(WorkoutPreset.created_at))\
                      .offset(offset)\
                      .limit(limit)\
                      .all()
        
        return presets, total

    async def get_workout_preset_by_id(self, preset_id: str, user_id: str) -> Optional[WorkoutPreset]:
        """Get specific workout preset by ID"""
        return self.db.query(WorkoutPreset)\
                     .filter(and_(
                         WorkoutPreset.id == preset_id,
                         (WorkoutPreset.user_id == user_id) | (WorkoutPreset.is_public == True)
                     ))\
                     .first()

    async def create_workout_preset(self, user_id: str, preset_data: WorkoutPresetCreate) -> WorkoutPreset:
        """Create a new workout preset"""
        preset = WorkoutPreset(
            user_id=user_id,
            name=preset_data.name.strip(),
            description=preset_data.description.strip() if preset_data.description else None,
            estimated_duration=preset_data.estimated_duration,
            estimated_calories=preset_data.estimated_calories,
            category=preset_data.category,
            difficulty_level=preset_data.difficulty_level,
            exercises_data=preset_data.exercises_data,
            is_public=preset_data.is_public,
            image_url=preset_data.image_url
        )
        
        self.db.add(preset)
        self.db.commit()
        self.db.refresh(preset)
        return preset

    async def update_workout_preset(
        self,
        preset_id: str,
        user_id: str,
        update_data: WorkoutPresetUpdate
    ) -> Optional[WorkoutPreset]:
        """Update a workout preset"""
        preset = self.db.query(WorkoutPreset)\
                       .filter(and_(WorkoutPreset.id == preset_id, WorkoutPreset.user_id == user_id))\
                       .first()
        
        if not preset:
            return None
        
        update_dict = update_data.dict(exclude_unset=True)
        for field, value in update_dict.items():
            if hasattr(preset, field):
                if isinstance(value, str):
                    value = value.strip()
                setattr(preset, field, value)
        
        preset.updated_at = datetime.utcnow()
        self.db.commit()
        self.db.refresh(preset)
        return preset

    async def delete_workout_preset(self, preset_id: str, user_id: str) -> bool:
        """Delete a workout preset"""
        preset = self.db.query(WorkoutPreset)\
                       .filter(and_(WorkoutPreset.id == preset_id, WorkoutPreset.user_id == user_id))\
                       .first()
        
        if not preset:
            return False
        
        self.db.delete(preset)
        self.db.commit()
        return True

    async def create_workout_from_preset(
        self,
        user_id: str,
        request_data: CreateWorkoutFromPresetRequest
    ) -> Optional[Workout]:
        """Create a workout from a preset"""
        preset = await self.get_workout_preset_by_id(str(request_data.preset_id), user_id)
        if not preset:
            return None
        
        # Convert preset exercises_data to WorkoutCreate format
        exercises = []
        for exercise_data in preset.exercises_data:
            sets = []
            for set_data in exercise_data.get('sets', []):
                sets.append(SetCreate(
                    reps=set_data['reps'],
                    weight=set_data['weight'],
                    completed=False  # New workout, sets not completed yet
                ))
            
            exercises.append(ExerciseCreate(
                name=exercise_data['name'],
                rest_time=exercise_data.get('rest_time'),
                notes=exercise_data.get('notes'),
                sets=sets
            ))
        
        workout_data = WorkoutCreate(
            name=preset.name,
            date=request_data.date,
            duration=preset.estimated_duration or 60,  # Default to 60 minutes
            calories=preset.estimated_calories or 300,  # Default to 300 calories
            notes=request_data.notes,
            exercises=exercises
        )
        
        # Increment usage count
        preset.usage_count += 1
        self.db.commit()
        
        return await self.create_workout(user_id, workout_data)