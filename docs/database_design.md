# Database Design Document: Animal Rescue Alert

## Database Schema & Entity Relationships

The system uses SQLAlchemy ORM mapping to relational database tables (SQLite by default, compatible with PostgreSQL).

```
   +-------------------+              +----------------------+
   |       Users       | 1          * |    Distress Reports  |
   +-------------------+--------------+----------------------+
   | id (PK)           |              | id (PK)              |
   | email (Unique)    |              | title                |
   | hashed_password   |              | description          |
   | full_name         |              | animal_type          |
   | role              |              | severity             |
   | phone             |              | status               |
   | created_at        |              | photo_url            |
   +---------+---------+              | latitude             |
             |                        | longitude            |
             | 1                      | address              |
             |                        | reporter_id (FK)     |
             v *                      | assigned_team_id (FK)|
   +-------------------+              | created_at           |
   |   Rescue Teams    |              | updated_at           |
   +-------------------+              +----------------------+
   | id (PK)           |                         ^
   | name              |                         | *
   | contact_phone     |                         |
   | area_of_operation |                         | 1
   | status            |                         |
   | leader_id (FK)    +-------------------------+
   | created_at        |
   +-------------------+
```

---

## Field Specifications

### 1. `users` Table
| Column Name | Type | Constraints | Description |
|---|---|---|---|
| `id` | Integer | Primary Key, Auto Increment | Unique User ID |
| `email` | String(255) | Unique, Indexed, Not Null | User login email |
| `hashed_password` | String(255) | Not Null | Bcrypt hashed password |
| `full_name` | String(100) | Not Null | User full name |
| `role` | String(50) | Not Null (Default: `user`) | Role (`user`, `rescue_team`, `admin`) |
| `phone` | String(20) | Nullable | Contact telephone number |
| `created_at` | DateTime | Default UTC now | Registration timestamp |

### 2. `reports` Table
| Column Name | Type | Constraints | Description |
|---|---|---|---|
| `id` | Integer | Primary Key, Auto Increment | Report ID |
| `title` | String(150) | Not Null | Headline summary of incident |
| `description` | Text | Not Null | Detailed distress description |
| `animal_type` | String(50) | Not Null | Species (`Dog`, `Cat`, `Bird`, `Wildlife`, `Other`) |
| `severity` | String(20) | Not Null (Default: `medium`) | Urgency level (`low`, `medium`, `high`, `critical`) |
| `status` | String(30) | Not Null (Default: `pending`) | Workflow state (`pending`, `assigned`, `in_progress`, `rescued`, `closed`) |
| `photo_url` | String(500) | Nullable | Path/URL to uploaded evidence image |
| `latitude` | Float | Not Null | Latitude coordinate |
| `longitude` | Float | Not Null | Longitude coordinate |
| `address` | String(255) | Nullable | Human readable address |
| `reporter_id` | Integer | Foreign Key (`users.id`) | Submitting user ID |
| `assigned_team_id` | Integer | Foreign Key (`rescue_teams.id`), Nullable | Assigned rescue unit |
| `created_at` | DateTime | Default UTC now | Creation timestamp |
| `updated_at` | DateTime | Default UTC now | Last modification timestamp |

### 3. `rescue_teams` Table
| Column Name | Type | Constraints | Description |
|---|---|---|---|
| `id` | Integer | Primary Key, Auto Increment | Team ID |
| `name` | String(100) | Not Null | Rescue organization/unit name |
| `contact_phone` | String(20) | Not Null | Direct emergency hotline |
| `area_of_operation` | String(150) | Not Null | Operational sector/city |
| `status` | String(30) | Default: `active` | Unit availability (`active`, `busy`, `offline`) |
| `leader_id` | Integer | Foreign Key (`users.id`) | Team leader user ID |
| `created_at` | DateTime | Default UTC now | Registration timestamp |
