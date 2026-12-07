# REST API Documentation: Animal Rescue Alert

Base URL: `http://localhost:8000/api`

---

## 🔐 Authentication Endpoints (`/auth`)

### `POST /api/auth/register`
Register a new user account.
- **Request Body**:
  ```json
  {
    "email": "reporter@example.com",
    "password": "SecretPassword123!",
    "full_name": "Alex Smith",
    "phone": "+1234567890",
    "role": "user" // "user" or "rescue_team"
  }
  ```
- **Response** (`201 Created`): User object with JWT token.

### `POST /api/auth/login`
Authenticate existing user.
- **Request Body**:
  ```json
  {
    "email": "reporter@example.com",
    "password": "SecretPassword123!"
  }
  ```
- **Response** (`200 OK`):
  ```json
  {
    "access_token": "<JWT_TOKEN>",
    "token_type": "bearer",
    "user": { "id": 1, "email": "reporter@example.com", "full_name": "Alex Smith", "role": "user" }
  }
  ```

### `GET /api/auth/me`
Retrieve currently logged-in user profile.
- **Headers**: `Authorization: Bearer <JWT_TOKEN>`
- **Response** (`200 OK`): User object.

---

## 🚨 Animal Report Endpoints (`/reports`)

### `GET /api/reports`
Retrieve list of animal distress reports. Supports query parameters `animal_type`, `severity`, `status`.
- **Response** (`200 OK`): Array of Report objects.

### `POST /api/reports`
Submit a new distress report with image upload and AI classification.
- **Content-Type**: `multipart/form-data`
- **Form Fields**: `title`, `description`, `latitude`, `longitude`, `address`, `animal_type` (optional), `file` (image file)
- **Response** (`201 Created`): Created report object including ML predicted species and severity rating.

### `GET /api/reports/{id}`
Fetch single report details.
- **Response** (`200 OK`): Report object with assigned rescue team details.

### `PATCH /api/reports/{id}/status`
Update report workflow status (`pending`, `assigned`, `in_progress`, `rescued`, `closed`).
- **Headers**: `Authorization: Bearer <JWT_TOKEN>`
- **Request Body**:
  ```json
  {
    "status": "in_progress",
    "assigned_team_id": 1
  }
  ```

---

## 🚑 Rescue Operations Endpoints (`/rescue`)

### `GET /api/rescue/teams`
List active rescue teams and units.

### `POST /api/rescue/teams`
Register a rescue unit.

### `GET /api/rescue/dashboard-stats`
Fetch aggregated rescue operational metrics (total reports, pending emergencies, active teams, rescued animals count).
