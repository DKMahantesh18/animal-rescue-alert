# Project Overview: Animal Rescue Alert

## 1. Background & Problem Statement
Millions of stray and wild animals around urban and rural areas suffer from vehicular accidents, physical abuse, illness, or extreme weather conditions. Citizens who witness animals in distress often face barriers:
- Lack of centralized platform to notify animal rescue organizations.
- Uncertainty regarding the animal's exact location.
- Inability to convey animal species or severity level accurately.
- Lack of real-time updates regarding rescue status.

## 2. Solution Overview
The **Animal Rescue Alert System** bridges the gap between concerned citizens, animal shelters, and emergency rescue personnel. It provides:
1. **Instant Geolocation Incident Filing**: Spot an animal -> Snap photo -> Auto-detect location -> Submit report.
2. **AI-Powered Species & Severity Classification**: Machine Learning model automatically analyzes uploaded images to identify animal species and flag critical urgency levels.
3. **Interactive Rescue Command Map**: Rescue personnel can view active distress alerts in real time with color-coded urgency badges.
4. **Transparent Status Tracking**: Citizens can track the rescue progress (Pending -> Assigned -> Rescued).

## 3. User Persona Roles
- **Citizen Reporter (`user`)**: Can submit distress reports, view public map, and track their reported cases.
- **Rescue Team Member (`rescue_team`)**: Accesses the command dashboard, accepts reports, navigates to coordinates, and updates operational statuses.
- **Administrator (`admin`)**: Manages system users, verifies rescue teams, and oversees system telemetry.

## 4. Key Metrics & Impact
- **Response Time Reduction**: Enables dispatchers to assign nearest rescue units rapidly.
- **Accuracy Improvement**: ML auto-classification assists dispatchers in prioritizing high-risk cases (e.g. hit-and-run vs minor injury).
- **Public Engagement**: Builds an active community of animal advocates.
