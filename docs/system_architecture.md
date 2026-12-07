# System Architecture: Animal Rescue Alert

## Architectural Diagram

```
+-----------------------------------------------------------------------+
|                           CLIENT LAYER                                |
|                                                                       |
|   +-----------------------+               +-----------------------+   |
|   |  React + Vite Web App |               |  Leaflet GIS Map      |   |
|   |  (Citizens / Rescue)  |               |  (Real-Time Markers)  |   |
|   +-----------+-----------+               +-----------+-----------+   |
+---------------+---------------------------------------+---------------+
                |                                       |
                | REST APIs (JSON / Multipart Forms)    |
                v                                       v
+-----------------------------------------------------------------------+
|                           BACKEND SERVICE                             |
|                                                                       |
|   +---------------------------------------------------------------+   |
|   |                     FastAPI Application                       |   |
|   |   +-------------------+  +-----------------+  +------------+  |   |
|   |   | Auth Routes       |  | Report Routes   |  | Rescue Rts |  |   |
|   |   +---------+---------+  +--------+--------+  +-----+------+  |   |
|   |             |                     |                 |         |   |
|   |             v                     v                 v         |   |
|   |   +--------------------------------------------------------+  |   |
|   |   |                  Services & Utils                      |  |   |
|   |   | (Auth Service, Report Service, Notification Service)   |  |   |
|   |   +---------------------------+----------------------------+  |   |
|   +-------------------------------+-------------------------------+   |
|                                   |                                   |
|       +---------------------------+---------------------------+       |
|       |                                                       |       |
|       v                                                       v       |
|  +----+------------------------+             +----------------+----+  |
|  |  ML Classifier Module       |             |  Database Layer     |  |
|  |  (Species & Severity Model) |             |  SQLAlchemy + DB    |  |
|  +-----------------------------+             +---------------------+  |
+-----------------------------------------------------------------------+
```

## System Components

1. **Frontend UI (React + Vite)**: Single Page Application (SPA) offering intuitive responsive views for reporting, interactive Leaflet mapping, user profiles, and a rescue team command dashboard.
2. **FastAPI REST API Server**: High-performance asynchronous Python backend managing data ingestion, authentication, business logic, file storage, and ML model invocations.
3. **ML Classifier Engine**: Image processing pipeline that analyzes uploaded photos to classify animal species (dog, cat, bird, wildlife) and assess condition severity (critical, high, medium, low).
4. **Relational Database (SQLAlchemy / SQLite / PostgreSQL)**: Stores structured records for users, animal distress reports, rescue teams, and status update histories.
