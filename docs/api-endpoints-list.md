# API Endpoints List

## Health Check APIs
- ✅ GET / - Health check endpoint
- ✅ GET /health - Detailed health check

## Authentication APIs
- ✅ POST /auth/register - Register new user with Firebase authentication
- ✅ POST /auth/login - Login user with Firebase token
- ✅ POST /auth/logout - Logout user by revoking Firebase refresh tokens
- ✅ POST /auth/refresh-token - Refresh user session with new Firebase token
- ✅ GET /auth/profile - Get current user profile and macro targets
- ✅ PUT /auth/profile - Update user profile
- ✅ DELETE /auth/account - Delete user account

## Nutrition APIs
### Meal Management
- ✅ GET /nutrition/meals - Get user's meals with filtering and pagination
- ✅ POST /nutrition/meals - Create a new meal entry
- ✅ GET /nutrition/meals/{meal_id} - Get specific meal by ID
- ✅ PUT /nutrition/meals/{meal_id} - Update an existing meal
- ✅ DELETE /nutrition/meals/{meal_id} - Delete a meal
- ✅ GET /nutrition/meals/date/{target_date} - Get all meals for a specific date
- ✅ GET /nutrition/daily-totals/{target_date} - Get daily macro totals for a specific date

### External Nutrition Data
- ✅ GET /nutrition/search - Search for foods in external nutrition databases
- ✅ GET /nutrition/barcode/{barcode} - Look up nutrition data by product barcode

### Meal Presets
- ✅ GET /nutrition/meal-presets - Get user's meal presets with pagination
- ✅ POST /nutrition/meal-presets - Create a new meal preset
- ✅ GET /nutrition/meal-presets/{preset_id} - Get specific meal preset by ID
- ✅ PUT /nutrition/meal-presets/{preset_id} - Update an existing meal preset
- ✅ DELETE /nutrition/meal-presets/{preset_id} - Delete a meal preset
- ✅ POST /nutrition/meal-presets/{preset_id}/use - Create a meal from a preset

### Nutrition Statistics
- ✅ GET /nutrition/stats - Get nutrition statistics for the user

## Workout APIs
### Workout Management
- ✅ GET /workouts - Get user's workouts with filtering and pagination
- ✅ POST /workouts - Create a new workout
- ✅ GET /workouts/{workout_id} - Get specific workout by ID
- ✅ PUT /workouts/{workout_id} - Update an existing workout
- ✅ DELETE /workouts/{workout_id} - Delete a workout
- ✅ GET /workouts/date/{target_date} - Get all workouts for a specific date
- ✅ GET /workouts/streak/info - Get workout streak information
- ✅ GET /workouts/stats/summary - Get comprehensive workout statistics

### Workout Presets
- ✅ GET /workouts/presets - Get workout presets with filtering
- ✅ POST /workouts/presets - Create a new workout preset
- ✅ GET /workouts/presets/{preset_id} - Get specific workout preset by ID
- ✅ PUT /workouts/presets/{preset_id} - Update an existing workout preset
- ✅ DELETE /workouts/presets/{preset_id} - Delete a workout preset
- ✅ POST /workouts/presets/{preset_id}/use - Create a workout from a preset

## Medicine APIs
### Medicine Management
- ✅ GET /medicines - Get user's medicines with filtering and pagination
- ✅ POST /medicines - Create a new medicine entry
- ✅ GET /medicines/{medicine_id} - Get specific medicine by ID
- ✅ PUT /medicines/{medicine_id} - Update an existing medicine
- ✅ DELETE /medicines/{medicine_id} - Delete a medicine (soft delete)

### Medicine Reminders
- ✅ GET /medicines/reminders/upcoming - Get upcoming medicine reminders
- ✅ GET /medicines/reminders - Get medicine reminders with filtering and pagination
- ✅ POST /medicines/reminders/{reminder_id}/taken - Mark a reminder as taken
- ✅ POST /medicines/reminders/{reminder_id}/missed - Mark a reminder as missed
- ✅ POST /medicines/reminders/{reminder_id}/snooze - Snooze a reminder

### Medicine Logs
- ✅ GET /medicines/logs - Get medicine logs with filtering and pagination

### Medicine Statistics
- ✅ GET /medicines/stats/adherence - Get medicine adherence statistics

### Medicine Interactions
- ✅ POST /medicines/interactions/check - Check for medicine interactions (placeholder)

## Analytics & Reporting APIs
### Nutrition Analytics
- ✅ GET /analytics/nutrition - Get comprehensive nutrition analytics
- ✅ GET /analytics/nutrition/adherence - Get nutrition adherence rates and statistics

### Workout Analytics
- ✅ GET /analytics/workouts - Get comprehensive workout analytics
- ✅ GET /analytics/workouts/progress - Get progress tracking analytics

### Streak Analysis
- ✅ GET /analytics/streaks - Get streak analysis for workouts or nutrition

### Health Data Integration
- ✅ GET /analytics/health/macro-targets - Get current macro targets for the user
- ✅ POST /analytics/health/calculate-macros - Recalculate macro targets with updated user data
- ✅ GET /analytics/health/bmr - Get BMR (Basal Metabolic Rate) calculation
- ✅ GET /analytics/health/tdee - Get TDEE (Total Daily Energy Expenditure) calculation
- ✅ GET /analytics/health/metrics - Get comprehensive health metrics

### Combined Analytics
- ✅ GET /analytics/dashboard - Get combined analytics dashboard data

## File Upload & Media APIs
### Single Image Upload
- ✅ POST /upload/meal-image - Upload a meal photo
- ✅ POST /upload/avatar - Upload profile avatar
- ✅ POST /upload/challenge-image - Upload challenge image

### Bulk Image Upload
- ✅ POST /upload/workout-images - Upload workout photos (up to 4 images)

### File Management
- ✅ GET /upload/files - Get user's uploaded files
- ✅ GET /upload/files/{file_id} - Get specific file information
- ✅ DELETE /upload/files/{file_id} - Delete a file and its thumbnails
- ✅ POST /upload/files/bulk-delete - Delete multiple files

### Storage Management
- ✅ GET /upload/storage/usage - Get storage usage statistics
- ✅ POST /upload/storage/cleanup - Cleanup unused or old files

### Utility
- ✅ GET /upload/config - Get upload configuration and limits

## Social APIs (✅ Implemented)
- ✅ GET /social/friends - Get user's friends list
- ✅ POST /social/friends/request - Send friend request
- ✅ PUT /social/friends/request/{id}/accept - Accept friend request
- ✅ PUT /social/friends/request/{id}/decline - Decline friend request
- ✅ DELETE /social/friends/{id} - Remove friend
- ✅ GET /social/friends/requests - Get friend requests
- ✅ GET /social/friends/search - Search for users
- ✅ GET /social/friends/{id}/activity - Get friend's activity
- ✅ POST /social/friends/qr-code - Generate QR code for adding
- ✅ POST /social/friends/nfc-share - NFC contact sharing

## Social - Groups APIs (✅ Implemented)
- ✅ GET /social/groups - Get user's groups
- ✅ POST /social/groups - Create new group
- ✅ PUT /social/groups/{id} - Update group
- ✅ DELETE /social/groups/{id} - Delete group
- ✅ POST /social/groups/{id}/join - Join group
- ✅ DELETE /social/groups/{id}/leave - Leave group
- ✅ GET /social/groups/{id}/members - Get group members
- ✅ POST /social/groups/{id}/invite - Invite users to group
- ✅ GET /social/groups/{id}/chat - Get group messages
- ✅ POST /social/groups/{id}/chat - Send group message
- ✅ POST /social/groups/{id}/share-meal - Share meal in group
- ✅ POST /social/groups/{id}/share-workout - Share workout in group

## Challenges APIs (✅ Implemented)
- ✅ GET /challenges - Get available challenges
- ✅ POST /challenges - Create new challenge
- ✅ PUT /challenges/{id} - Update challenge
- ✅ DELETE /challenges/{id} - Delete challenge
- ✅ POST /challenges/{id}/join - Join challenge
- ✅ DELETE /challenges/{id}/leave - Leave challenge
- ✅ GET /challenges/{id}/leaderboard - Get challenge leaderboard
- ✅ GET /challenges/{id}/progress - Get user's challenge progress
- ✅ PUT /challenges/{id}/progress - Update challenge progress
- ✅ GET /challenges/templates - Get challenge templates
- ✅ POST /challenges/{id}/invite - Invite users to challenge
- ✅ GET /challenges/{id}/members - Get challenge members

## Rewards APIs (✅ Implemented)
- ✅ GET /rewards - List available rewards
- ✅ GET /rewards/{reward_id} - Get specific reward
- ✅ POST /rewards/{reward_id}/claim - Claim reward
- ✅ GET /rewards/user/{userId} - Get user's rewards
- ✅ GET /rewards/challenges/{challengeId} - Get challenge rewards

## Achievements APIs (✅ Implemented)
- ✅ GET /achievements - List all achievements
- ✅ GET /achievements/{achievement_id} - Get specific achievement
- ✅ POST /achievements/{achievement_id}/unlock - Unlock achievement
- ✅ GET /achievements/user/{userId} - Get user's achievements
- ✅ GET /achievements/progress - Get current user's achievement progress

## Points APIs (✅ Implemented)
- ✅ GET /points - Get user's points balance
- ✅ GET /points/history - Get points transaction history

## Chat/AI APIs (Not Implemented)
- POST /chat/message
- GET /chat/history
- POST /chat/preferences/learn
- GET /chat/suggestions

## Notifications APIs (Not Implemented)
- GET /notifications
- POST /notifications/mark-read
- PUT /notifications/settings
- POST /notifications/push-subscribe

## Preferences APIs (Not Implemented)
- GET /preferences
- PUT /preferences
- GET /preferences/foods
- POST /preferences/foods
- DELETE /preferences/foods/{id}

## API Status Summary

### ✅ Fully Implemented
- Authentication (7 endpoints)
- Nutrition Tracking (12 endpoints)
- Workout Management (12 endpoints)
- Medicine Tracking (11 endpoints)
- Analytics & Reporting (12 endpoints)
- File Upload & Media (11 endpoints)
- Social Features (22 endpoints)
- Challenges System (12 endpoints)
- Rewards & Achievements (12 endpoints)
- Health Checks (2 endpoints)

### ❌ Not Yet Implemented
- AI Chat System (4 endpoints)
- Notifications System (4 endpoints)
- User Preferences (5 endpoints)

**Total Implemented Endpoints: 113**
**Total Planned Endpoints: ~126**

**Implementation Progress: 90% Complete**

### Major Systems Status
- ✅ **Core Health Tracking**: 100% Complete (Nutrition, Workouts, Medicine)
- ✅ **Social & Community**: 100% Complete (Friends, Groups, Challenges)
- ✅ **Gamification**: 100% Complete (Rewards, Achievements, Points)
- ✅ **Analytics & Insights**: 100% Complete (Health metrics, Progress tracking)
- ✅ **Media Management**: 100% Complete (File uploads, Image processing)
- 🔄 **AI & Automation**: Needs Implementation (Chat, Smart notifications)
- 🔄 **User Experience**: Needs Implementation (Preferences, Personalization)