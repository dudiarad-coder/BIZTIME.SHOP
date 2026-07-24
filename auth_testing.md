# Auth-Gated App Testing Playbook (Emergent Google Auth)

NOTE - Do not be satisfied until you've tested the app completely, especially the auth-gated pages.

## Step 1: Create Test User & Session
mongosh --eval "
use('test_database');
var userId = 'test-user-' + Date.now();
var sessionToken = 'test_session_' + Date.now();
db.users.insertOne({
  user_id: userId,
  email: 'test.user.' + Date.now() + '@example.com',
  name: 'Test User',
  picture: 'https://via.placeholder.com/150',
  role: 'user',
  language: 'he',
  plan: 'trial',
  trial_ends_at: new Date(Date.now() + 3*24*60*60*1000).toISOString(),
  created_at: new Date()
});
db.user_sessions.insertOne({
  user_id: userId,
  session_token: sessionToken,
  expires_at: new Date(Date.now() + 7*24*60*60*1000),
  created_at: new Date()
});
print('Session token: ' + sessionToken);
print('User ID: ' + userId);
"

## Step 2: Test Backend API
curl -X GET "$API_URL/api/auth/me" -H "Authorization: Bearer YOUR_SESSION_TOKEN"
curl -X GET "$API_URL/api/projects" -H "Authorization: Bearer YOUR_SESSION_TOKEN"

## Step 3: Browser Testing
// Set cookie and navigate
await page.context.add_cookies([{
    "name": "session_token",
    "value": "YOUR_SESSION_TOKEN",
    "domain": "your-app.com",
    "path": "/",
    "httpOnly": true,
    "secure": true,
    "sameSite": "None"
}]);
await page.goto("https://your-app.com/dashboard");

## Quick Debug
mongosh --eval "use('test_database'); db.users.find().limit(2).pretty(); db.user_sessions.find().limit(2).pretty();"

## Clean test data
mongosh --eval "use('test_database'); db.users.deleteMany({email: /test\.user\./}); db.user_sessions.deleteMany({session_token: /test_session/});"

## Checklist
- User document has user_id field (custom UUID, MongoDB's _id is separate)
- Session user_id matches user's user_id exactly
- All queries use {"_id": 0} projection
- Backend queries use user_id (not _id or id)
- /api/auth/me returns user data (not 401/404)
- Browser loads dashboard (not login page)

## App-specific notes
- Backend endpoint: POST /api/auth/google-session (exchanges session_id for session_token)
- Frontend: session_id detected in URL hash by AppRouter (App.js), rendered by AuthCallback.js
- Google login buttons: data-testid="google-login-button" (LoginPage), data-testid="google-register-button" (RegisterPage)
- Redirect URL: window.location.origin + '/dashboard'
- New Google users get a 3-day trial automatically (plan: trial)
- Email/password auth coexists: admin@biztime.com / Admin123!
