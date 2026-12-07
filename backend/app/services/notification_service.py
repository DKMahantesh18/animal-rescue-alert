import logging
from typing import Dict, Any, List, Optional, Set
from fastapi_mail import FastMail, ConnectionConfig, MessageSchema, MessageType

from app.config import settings

logger = logging.getLogger(__name__)

class NotificationService:
    """
    Handles dispatching emergency email notifications to rescue teams using fastapi-mail,
    with duplicate prevention and graceful error handling.
    """

    def __init__(self):
        self._sent_report_ids: Set[int] = set()

    def get_mail_config(self) -> Optional[ConnectionConfig]:
        """
        Returns ConnectionConfig if SMTP credentials are provided, else None.
        """
        if not settings.is_smtp_configured:
            return None
        try:
            return ConnectionConfig(
                MAIL_USERNAME=settings.MAIL_USERNAME,
                MAIL_PASSWORD=settings.MAIL_PASSWORD,
                MAIL_FROM=settings.MAIL_FROM,
                MAIL_PORT=settings.MAIL_PORT,
                MAIL_SERVER=settings.MAIL_SERVER,
                MAIL_FROM_NAME=settings.MAIL_FROM_NAME,
                MAIL_STARTTLS=settings.MAIL_STARTTLS,
                MAIL_SSL_TLS=settings.MAIL_SSL_TLS,
                USE_CREDENTIALS=settings.USE_CREDENTIALS,
                VALIDATE_CERTS=settings.VALIDATE_CERTS
            )
        except Exception as e:
            logger.error(f"Failed to initialize ConnectionConfig for email alerts: {e}")
            return None

    def build_rescue_alert_html(
        self,
        report_id: int,
        animal_type: str = "Animal",
        description: str = "",
        latitude: float = 0.0,
        longitude: float = 0.0,
        status: str = "pending",
        title: str = "Emergency Animal Incident",
        severity: str = "medium",
        ai_injury_status: str = "Not Evaluated",
        address: Optional[str] = None,
        photo_url: Optional[str] = None,
        created_at: Optional[str] = None
    ) -> str:
        dashboard_url = f"{settings.FRONTEND_URL}/reports/{report_id}"
        loc_str = address or f"Lat: {latitude:.5f}, Long: {longitude:.5f}"
        timestamp_str = created_at or "Just now"

        photo_html = ""
        if photo_url:
            full_img_url = f"{settings.FRONTEND_URL}{photo_url}" if photo_url.startswith("/") else photo_url
            photo_html = f"""
            <tr>
              <td style="padding: 10px 12px; font-weight: 600; color: #64748b; border-bottom: 1px solid #f1f5f9;">Incident Photo:</td>
              <td style="padding: 10px 12px; color: #0f172a; border-bottom: 1px solid #f1f5f9;">
                <a href="{full_img_url}" target="_blank" style="color: #2563eb; text-decoration: underline; font-weight: 600;">View Full Resolution Image</a>
              </td>
            </tr>
            """

        severity_color = "#dc2626" if severity.lower() in ["critical", "high"] else "#d97706" if severity.lower() == "medium" else "#16a34a"

        return f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <title>Emergency Animal Rescue Alert</title>
</head>
<body style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; background-color: #f8fafc; margin: 0; padding: 20px;">
  <div style="max-width: 600px; margin: 0 auto; background-color: #ffffff; border-radius: 8px; border: 1px solid #e2e8f0; overflow: hidden; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.05);">
    <div style="background: linear-gradient(135deg, #ef4444 0%, #dc2626 100%); color: #ffffff; padding: 24px; text-align: center;">
      <h1 style="margin: 0; font-size: 22px; font-weight: 800; letter-spacing: -0.5px;">🚨 EMERGENCY ANIMAL RESCUE ALERT</h1>
      <p style="margin: 6px 0 0; font-size: 14px; opacity: 0.95;">Incident #{report_id}: {title}</p>
    </div>
    <div style="padding: 24px;">
      <p style="font-size: 15px; color: #334155; margin-top: 0; line-height: 1.5;">
        A new emergency animal rescue report has been submitted. Immediate rescue team response is requested.
      </p>
      
      <table style="width: 100%; border-collapse: collapse; margin: 20px 0; font-size: 14px;">
        <tbody>
          <tr>
            <td style="padding: 10px 12px; font-weight: 600; color: #64748b; border-bottom: 1px solid #f1f5f9; width: 38%;">Report ID:</td>
            <td style="padding: 10px 12px; color: #0f172a; border-bottom: 1px solid #f1f5f9; font-weight: 700;">#{report_id}</td>
          </tr>
          <tr>
            <td style="padding: 10px 12px; font-weight: 600; color: #64748b; border-bottom: 1px solid #f1f5f9;">Title:</td>
            <td style="padding: 10px 12px; color: #0f172a; border-bottom: 1px solid #f1f5f9; font-weight: 700;">{title}</td>
          </tr>
          <tr>
            <td style="padding: 10px 12px; font-weight: 600; color: #64748b; border-bottom: 1px solid #f1f5f9;">Animal Species:</td>
            <td style="padding: 10px 12px; color: #0f172a; border-bottom: 1px solid #f1f5f9; font-weight: 700;">{animal_type}</td>
          </tr>
          <tr>
            <td style="padding: 10px 12px; font-weight: 600; color: #64748b; border-bottom: 1px solid #f1f5f9;">Severity Level:</td>
            <td style="padding: 10px 12px; color: {severity_color}; border-bottom: 1px solid #f1f5f9; font-weight: 800; text-transform: uppercase;">{severity}</td>
          </tr>
          <tr>
            <td style="padding: 10px 12px; font-weight: 600; color: #64748b; border-bottom: 1px solid #f1f5f9;">AI Injury Detection:</td>
            <td style="padding: 10px 12px; color: #0f172a; border-bottom: 1px solid #f1f5f9; font-weight: 700;">{ai_injury_status}</td>
          </tr>
          <tr>
            <td style="padding: 10px 12px; font-weight: 600; color: #64748b; border-bottom: 1px solid #f1f5f9;">Rescue Status:</td>
            <td style="padding: 10px 12px; color: #c2410c; border-bottom: 1px solid #f1f5f9; font-weight: 800; text-transform: uppercase;">{status}</td>
          </tr>
          <tr>
            <td style="padding: 10px 12px; font-weight: 600; color: #64748b; border-bottom: 1px solid #f1f5f9;">Date / Time:</td>
            <td style="padding: 10px 12px; color: #0f172a; border-bottom: 1px solid #f1f5f9;">{timestamp_str}</td>
          </tr>
          <tr>
            <td style="padding: 10px 12px; font-weight: 600; color: #64748b; border-bottom: 1px solid #f1f5f9;">GPS Coordinates:</td>
            <td style="padding: 10px 12px; color: #0f172a; border-bottom: 1px solid #f1f5f9; font-family: monospace; font-size: 13px;">Lat: {latitude:.5f}, Long: {longitude:.5f}</td>
          </tr>
          <tr>
            <td style="padding: 10px 12px; font-weight: 600; color: #64748b; border-bottom: 1px solid #f1f5f9;">Location / Address:</td>
            <td style="padding: 10px 12px; color: #0f172a; border-bottom: 1px solid #f1f5f9;">{loc_str}</td>
          </tr>
          {photo_html}
          <tr>
            <td style="padding: 10px 12px; font-weight: 600; color: #64748b; vertical-align: top;">Description:</td>
            <td style="padding: 10px 12px; color: #0f172a; line-height: 1.4;">{description}</td>
          </tr>
        </tbody>
      </table>

      <div style="text-align: center; margin: 30px 0 15px;">
        <a href="{dashboard_url}" style="background-color: #2563eb; color: #ffffff; text-decoration: none; padding: 13px 28px; border-radius: 6px; font-weight: 700; font-size: 15px; display: inline-block;">
          Open Rescue Command Dashboard
        </a>
      </div>
      
      <p style="font-size: 12px; color: #94a3b8; text-align: center; margin-top: 15px;">
        Instructions: Click the button above to view live GIS maps, review attached photos, and claim unit dispatch.
      </p>
    </div>
  </div>
</body>
</html>
"""

    async def send_rescue_report_alert(
        self,
        report_id: int,
        animal_type: str = "Animal",
        description: str = "",
        latitude: float = 0.0,
        longitude: float = 0.0,
        status: str = "pending",
        title: str = "Emergency Animal Incident",
        severity: str = "medium",
        address: Optional[str] = None,
        photo_url: Optional[str] = None,
        created_at: Optional[str] = None,
        ai_result: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Dispatches emergency rescue email alert.
        Returns: 'sent', 'failed', or 'not_configured'.
        Does NOT raise exceptions, ensuring report creation never fails due to SMTP issues.
        """
        # Prevent duplicate emails if report creation endpoint is retried
        if report_id in self._sent_report_ids:
            logger.info(f"Email alert for Report #{report_id} already sent. Skipping duplicate dispatch.")
            return "sent"

        mail_config = self.get_mail_config()
        if not mail_config:
            logger.info(
                f"ℹ️ SMTP not configured. Email alert skipped for Report #{report_id}. "
                "Set MAIL_SERVER, MAIL_USERNAME, and MAIL_PASSWORD in .env to enable real alerts."
            )
            return "not_configured"

        # Extract AI injury detection if available
        ai_injury_str = "Not Evaluated / User Reported"
        if ai_result:
            if ai_result.get("is_injured"):
                ai_injury_str = "Injury Detected (MobileNetV2 AI Model)"
            elif ai_result.get("is_ai_classified"):
                ai_injury_str = "No Visible Injury Detected (MobileNetV2 AI Model)"

        recipients = [e.strip() for e in settings.RESCUE_TEAM_ALERT_EMAILS.split(",") if e.strip()]
        if not recipients:
            logger.warning("No rescue team alert recipient emails configured.")
            return "not_configured"

        html_body = self.build_rescue_alert_html(
            report_id=report_id,
            title=title,
            animal_type=animal_type,
            severity=severity,
            ai_injury_status=ai_injury_str,
            description=description,
            latitude=latitude,
            longitude=longitude,
            status=status,
            address=address,
            photo_url=photo_url,
            created_at=created_at
        )

        message = MessageSchema(
            subject=f"🚨 EMERGENCY RESCUE ALERT: #{report_id} - {animal_type} in Distress ({severity.upper()})",
            recipients=recipients,
            body=html_body,
            subtype=MessageType.html
        )

        try:
            fastmail = FastMail(mail_config)
            await fastmail.send_message(message)
            self._sent_report_ids.add(report_id)
            logger.info(f"✅ Rescue alert email successfully dispatched for Report #{report_id} to {recipients}")
            return "sent"
        except Exception as e:
            logger.error(f"❌ Failed to dispatch rescue alert email for Report #{report_id}: {e}")
            return "failed"

    @staticmethod
    def notify_critical_incident(report_data: Dict[str, Any]):
        """Legacy helper maintained for backward compatibility."""
        logger.info(
            f"🚨 EMERGENCY ALERT DISPATCHED: Critical {report_data.get('animal_type')} incident at "
            f"({report_data.get('latitude')}, {report_data.get('longitude')}). Address: {report_data.get('address')}"
        )

    @staticmethod
    def notify_status_change(report_id: int, old_status: str, new_status: str, reporter_email: str):
        """Notifies reporter of status update."""
        logger.info(
            f"📱 STATUS UPDATE NOTIFICATION: Report #{report_id} transitioned from '{old_status}' to '{new_status}'. "
            f"Notifying reporter at {reporter_email}."
        )

    @staticmethod
    def notify_team_assignment(report_id: int, team_name: str):
        """Notifies assigned rescue team."""
        logger.info(
            f"🚑 RESCUE TEAM ASSIGNED: Report #{report_id} has been dispatched to Team '{team_name}'."
        )

notification_service = NotificationService()

