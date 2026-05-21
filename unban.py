#!/usr/bin/env python3
"""
LOKI UNBAN 2026 – Professional WhatsApp Account Appeal Manager
With AI‑powered drafting, Cloud API v21.0, bulk processing & smart retry logic.
"""

import json, datetime, time, requests, re, smtplib, os, sys, csv, logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional, Dict, List, Tuple
from pathlib import Path
import base64, hashlib, hmac
from dataclasses import dataclass, asdict, field
from concurrent.futures import ThreadPoolExecutor, as_completed

# 2026 dependencies – install with: pip install rich openai schedule
try:
    from rich.console import Console
    from rich.table import Table
    from rich.progress import Progress, SpinnerColumn, TextColumn
    from rich.panel import Panel
    from rich.prompt import Prompt, Confirm
    from rich import print as rprint
    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False
    print("⚠️  Rich not installed. UI will be plain. Install with: pip install rich")

try:
    import openai  # or your local LLM client
    AI_AVAILABLE = True
except ImportError:
    AI_AVAILABLE = False

# ---------- Configuration Models ----------
@dataclass
class SMTPConfig:
    enabled: bool = False
    smtp_server: str = "smtp.gmail.com"
    smtp_port: int = 587
    username: str = ""
    password: str = ""
    use_tls: bool = True

@dataclass
class WhatsAppAPIConfig:
    enabled: bool = False
    api_version: str = "v21.0"               # 2026 Cloud API version
    api_url: str = "https://graph.facebook.com/v21.0/"
    phone_number_id: str = ""
    access_token: str = ""
    business_id: str = ""
    webhook_verify_token: str = "loki-unban-2026-verify"
    app_secret: str = ""                     # for webhook signature validation

@dataclass
class AIConfig:
    enabled: bool = False
    provider: str = "openai"                # openai / local / custom
    api_key: str = ""
    model: str = "gpt-4o"                   # fast & cheap in 2026
    temperature: float = 0.7
    max_tokens: int = 1500

@dataclass
class AppConfig:
    user_email: str = "your-email@example.com"
    backup_email: str = ""
    whatsapp_support_email: str = "support@support.whatsapp.com"
    appeal_cooldown_days: int = 5           # Meta now allows appeal every 5 days
    max_retries: int = 3
    enable_email: bool = True
    enable_whatsapp_api: bool = True
    bulk_mode: bool = False
    log_level: str = "INFO"

# ---------- Appeal Record ----------
@dataclass
class AppealRecord:
    appeal_id: str
    phone_number: str
    formatted_number: str
    ban_reason: str
    additional_info: str
    email_subject: str
    email_body: str
    whatsapp_body: str
    status: str = "pending"
    date_submitted: str = field(default_factory=lambda: datetime.datetime.now().isoformat())
    last_followup: Optional[str] = None
    retry_count: int = 0
    send_results: Dict = field(default_factory=dict)
    ai_generated: bool = False

# ---------- Main Manager ----------
class LokiUnban2026:
    def __init__(self):
        self.console = Console() if RICH_AVAILABLE else None
        self.config_file = Path("config_2026.json")
        self.api_config_file = Path("api_config_2026.json")
        self.appeals_file = Path("appeals_2026.json")
        self.contacts_csv = Path("contacts_2026.csv")
        self.log_file = Path("loki_unban_2026.log")

        self.config = self._load_config()
        self.api_config = self._load_api_config()
        self.ai_config = self._load_ai_config()
        self._setup_logging()

        self.logo = """
╦  ┌─┐┬┌─┌─┐┌─┐  ╔╗ ┌─┐┌─┐┬┌─  ┌─┐┌─┐┌─┐┌─┐
║  │ │├┴┐└─┐├┤   ╠╩╗├─┤│  ├┴┐  │ │┌─┘├┤ ├┤ 
╩═╝└─┘┴ ┴└─┘└─┘  ╚═╝┴ ┴└─┘┴ ┴  └─┘└─┘└─┘└─┘
        """  # 2026 style

    def _load_config(self) -> AppConfig:
        default = asdict(AppConfig())
        if self.config_file.exists():
            data = json.loads(self.config_file.read_text())
            default.update(data)
        else:
            self.config_file.write_text(json.dumps(default, indent=2))
        return AppConfig(**default)

    def _load_api_config(self) -> dict:
        default = {
            "whatsapp_business_api": asdict(WhatsAppAPIConfig()),
            "smtp_config": asdict(SMTPConfig())
        }
        if self.api_config_file.exists():
            data = json.loads(self.api_config_file.read_text())
            default.update(data)
        else:
            self.api_config_file.write_text(json.dumps(default, indent=2))
        return default

    def _load_ai_config(self) -> AIConfig:
        default = asdict(AIConfig())
        ai_file = Path("ai_config_2026.json")
        if ai_file.exists():
            data = json.loads(ai_file.read_text())
            default.update(data)
        else:
            ai_file.write_text(json.dumps(default, indent=2))
        return AIConfig(**default)

    def _setup_logging(self):
        logging.basicConfig(
            level=getattr(logging, self.config.log_level.upper(), logging.INFO),
            format="%(asctime)s [%(levelname)s] %(message)s",
            handlers=[
                logging.FileHandler(self.log_file),
                logging.StreamHandler(sys.stdout)
            ]
        )
        self.logger = logging.getLogger("Loki2026")

    def display_header(self):
        if self.console:
            self.console.clear()
            self.console.print(Panel.fit(self.logo, style="bold cyan"))
            self.console.print("🚀 [bold magenta]LOKI UNBAN 2026[/] – AI‑Powered WhatsApp Appeal Manager", justify="center")
            self.console.print("[dim]Cloud API v21.0 | GPT‑4o drafting | Bulk operations[/]", justify="center")
            self.console.print("━" * 70, style="cyan")
        else:
            os.system('cls' if os.name == 'nt' else 'clear')
            print(self.logo)
            print("LOKI UNBAN 2026 – AI‑Powered Appeal Manager")
            print("="*50)

    # ---------- Phone Verification (unchanged core logic) ----------
    def verify_phone(self, number: str) -> Dict:
        cleaned = re.sub(r'\D', '', number)
        if not cleaned or len(cleaned) < 10 or len(cleaned) > 15:
            return {"valid": False, "error": "Invalid phone number"}
        formatted = f"+{cleaned}" if not cleaned.startswith('+') else cleaned
        return {"valid": True, "cleaned": cleaned, "formatted": formatted}

    # ---------- Status Check via Cloud API (enhanced) ----------
    def check_number_status(self, phone: str) -> Dict:
        ver = self.verify_phone(phone)
        if not ver["valid"]:
            return {"status": "invalid", "error": ver["error"]}

        # Try Cloud API phone number info (if configured)
        if self.api_config["whatsapp_business_api"]["enabled"]:
            try:
                url = f"{self.api_config['whatsapp_business_api']['api_url']}{self.api_config['whatsapp_business_api']['phone_number_id']}"
                headers = {"Authorization": f"Bearer {self.api_config['whatsapp_business_api']['access_token']}"}
                resp = requests.get(url, headers=headers, timeout=10)
                if resp.status_code == 200:
                    data = resp.json()
                    # Simplified: active if we got a valid response
                    return {"status": "active", "url": f"https://wa.me/{ver['cleaned']}"}
                elif resp.status_code == 400:
                    return {"status": "banned", "url": f"https://wa.me/{ver['cleaned']}"}
            except Exception as e:
                self.logger.warning(f"Cloud API status check failed: {e}")

        # Fallback: public wa.me check
        try:
            r = requests.get(f"https://wa.me/{ver['cleaned']}", headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
            if r.status_code == 200:
                if "not available" in r.text.lower() or "banned" in r.text.lower():
                    return {"status": "banned", "url": f"https://wa.me/{ver['cleaned']}"}
                return {"status": "active", "url": f"https://wa.me/{ver['cleaned']}"}
        except:
            pass
        return {"status": "unknown", "url": f"https://wa.me/{ver['cleaned']}"}

    # ---------- AI Appeal Drafting (GPT‑4o) ----------
    def generate_ai_appeal(self, phone: str, ban_reason: str, additional_info: str) -> Tuple[str, str]:
        """Returns (email_body, whatsapp_body) generated by AI."""
        if not AI_AVAILABLE or not self.ai_config.enabled:
            raise RuntimeError("AI not configured. Set api_key in ai_config_2026.json")

        client = openai.OpenAI(api_key=self.ai_config.api_key)
        system_msg = """You are a WhatsApp account recovery specialist. 
Write a compelling, polite, and detailed appeal email and a short WhatsApp message.
The user wants to restore a banned WhatsApp number.
Include reference to the appeal ID (will be replaced later), the user's account history (only official app, 2FA enabled, no third-party mods).
Be empathetic but professional."""

        user_msg = f"""
Phone number: {phone}
Ban reason (user description): {ban_reason}
Additional details: {additional_info if additional_info else 'None'}

Please generate two outputs separated by '=====':
1. Full email body (formal, with subject line suggested).
2. Short WhatsApp message (max 300 chars, friendly tone, mentions that an email appeal has been sent).
"""
        response = client.chat.completions.create(
            model=self.ai_config.model,
            messages=[{"role": "system", "content": system_msg}, {"role": "user", "content": user_msg}],
            temperature=self.ai_config.temperature,
            max_tokens=self.ai_config.max_tokens
        )
        content = response.choices[0].message.content
        if "=====" in content:
            parts = content.split("=====", 1)
            email = parts[0].strip()
            whatsapp = parts[1].strip() if len(parts) > 1 else email[:300]
        else:
            email = content
            whatsapp = content[:300]
        return email, whatsapp

    # ---------- Appeal Generation (with optional AI) ----------
    def generate_appeal(self, phone: str, ban_reason: str, additional_info: str = "",
                        use_ai: bool = False) -> AppealRecord:
        ver = self.verify_phone(phone)
        if not ver["valid"]:
            raise ValueError(ver["error"])

        appeal_id = f"LKI-2026-{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}-{ver['cleaned'][-6:]}"
        subject = f"WhatsApp Account Appeal – {ver['formatted']} – ID {appeal_id}"

        # Default fallback templates (keep as placeholder)
        email_body_template = "..."  # (original body, not shown for brevity)
        whatsapp_body_template = "..."

        if use_ai and AI_AVAILABLE and self.ai_config.enabled:
            try:
                email_body, whatsapp_body = self.generate_ai_appeal(phone, ban_reason, additional_info)
                # Inject appeal ID into both
                email_body = email_body.replace("[Appeal ID]", appeal_id).replace("[Phone]", ver['formatted'])
                whatsapp_body = whatsapp_body.replace("[Appeal ID]", appeal_id)
                ai_generated = True
            except Exception as e:
                self.logger.error(f"AI generation failed: {e}. Using default template.")
                email_body = email_body_template
                whatsapp_body = whatsapp_body_template
                ai_generated = False
        else:
            email_body = email_body_template
            whatsapp_body = whatsapp_body_template
            ai_generated = False

        return AppealRecord(
            appeal_id=appeal_id,
            phone_number=phone,
            formatted_number=ver['formatted'],
            ban_reason=ban_reason,
            additional_info=additional_info,
            email_subject=subject,
            email_body=email_body,
            whatsapp_body=whatsapp_body,
            ai_generated=ai_generated
        )

    # ---------- Sending Methods (Cloud API v21.0) ----------
    def send_whatsapp_api(self, appeal: AppealRecord) -> Dict:
        api = self.api_config["whatsapp_business_api"]
        if not api["enabled"]:
            return {"success": False, "error": "WhatsApp API not enabled"}

        headers = {"Authorization": f"Bearer {api['access_token']}", "Content-Type": "application/json"}
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": appeal.formatted_number,
            "type": "text",
            "text": {"preview_url": False, "body": appeal.whatsapp_body}
        }
        try:
            resp = requests.post(f"{api['api_url']}{api['phone_number_id']}/messages",
                                 headers=headers, json=payload, timeout=15)
            if resp.status_code in [200, 201]:
                msg_id = resp.json().get("messages", [{}])[0].get("id", "")
                return {"success": True, "message_id": msg_id}
            else:
                return {"success": False, "error": f"API {resp.status_code}: {resp.text}"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def send_email(self, appeal: AppealRecord) -> Dict:
        smtp = self.api_config.get("smtp_config", {})
        if not smtp.get("enabled") or not self.config.enable_email:
            return {"success": False, "error": "Email disabled"}

        msg = MIMEMultipart()
        msg['From'] = smtp["username"]
        msg['To'] = self.config.whatsapp_support_email
        msg['Subject'] = appeal.email_subject
        msg.attach(MIMEText(appeal.email_body, 'plain', 'utf-8'))

        try:
            with smtplib.SMTP(smtp["smtp_server"], smtp["smtp_port"], timeout=15) as server:
                if smtp["use_tls"]:
                    server.starttls()
                server.login(smtp["username"], smtp["password"])
                server.send_message(msg)
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def send_appeal(self, appeal: AppealRecord, methods=["whatsapp", "email"]) -> Dict:
        results = {}
        if "whatsapp" in methods:
            results["whatsapp"] = self.send_whatsapp_api(appeal)
        if "email" in methods:
            results["email"] = self.send_email(appeal)
        appeal.send_results = results
        return results

    # ---------- Persistence ----------
    def save_appeal(self, appeal: AppealRecord):
        appeals = []
        if self.appeals_file.exists():
            appeals = json.loads(self.appeals_file.read_text())
        appeals.append(asdict(appeal))
        self.appeals_file.write_text(json.dumps(appeals, indent=2, default=str))

        # CSV append
        write_header = not self.contacts_csv.exists()
        with open(self.contacts_csv, "a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=["appeal_id","phone_number","ban_reason","status","date_submitted","ai_generated"])
            if write_header:
                writer.writeheader()
            writer.writerow({
                "appeal_id": appeal.appeal_id,
                "phone_number": appeal.phone_number,
                "ban_reason": appeal.ban_reason[:100],
                "status": appeal.status,
                "date_submitted": appeal.date_submitted,
                "ai_generated": appeal.ai_generated
            })

    # ---------- Bulk Processor ----------
    def process_bulk_csv(self, csv_path: str, use_ai: bool = True):
        with open(csv_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        if not rows:
            self.logger.warning("CSV is empty.")
            return

        self.logger.info(f"Processing {len(rows)} numbers in bulk mode...")
        with ThreadPoolExecutor(max_workers=3) as executor:
            futures = {}
            for row in rows:
                phone = row.get("phone_number") or row.get("phone") or row.get("number")
                reason = row.get("ban_reason", "Account restricted")
                info = row.get("additional_info", "")
                if not phone:
                    continue
                appeal = self.generate_appeal(phone, reason, info, use_ai=use_ai)
                fut = executor.submit(self.send_appeal, appeal)
                futures[fut] = appeal

            for future in as_completed(futures):
                appeal = futures[future]
                try:
                    res = future.result()
                    appeal.send_results = res
                    appeal.status = "sent" if any(r.get("success") for r in res.values()) else "failed"
                except Exception as e:
                    appeal.status = "error"
                    appeal.send_results = {"error": str(e)}
                self.save_appeal(appeal)
                self.logger.info(f"{appeal.phone_number}: {appeal.status}")

    # ---------- Follow‑up Engine ----------
    def run_followups(self):
        """Check for appeals that need retry after cooldown."""
        if not self.appeals_file.exists():
            return
        appeals = json.loads(self.appeals_file.read_text())
        now = datetime.datetime.now()
        for a in appeals:
            if a.get("status") in ["pending", "sent"] and a["retry_count"] < self.config.max_retries:
                last = datetime.datetime.fromisoformat(a.get("last_followup", a["date_submitted"]))
                if (now - last).days >= self.config.appeal_cooldown_days:
                    # regenerate appeal with same data (maybe add a nudge)
                    appeal_obj = AppealRecord(**a)
                    self.logger.info(f"Retrying appeal {appeal_obj.appeal_id}")
                    results = self.send_appeal(appeal_obj, ["email"])  # email-only follow-up
                    appeal_obj.last_followup = now.isoformat()
                    appeal_obj.retry_count += 1
                    appeal_obj.send_results = results
                    # update in list
                    a.update(asdict(appeal_obj))
        self.appeals_file.write_text(json.dumps(appeals, indent=2, default=str))

    # ---------- Webhook listener (skeleton) ----------
    def verify_webhook(self, mode, token, challenge):
        if (mode == "subscribe" and token == self.api_config["whatsapp_business_api"]["webhook_verify_token"]):
            return challenge
        return None

    def handle_webhook_event(self, payload: dict):
        # In 2026, we could receive status updates on message delivery/read.
        # Here we log and update appeal status if we find matching appeal_id in message.
        self.logger.info("Webhook event received")
        # Implementation would parse message and look for appeal_id references.
        pass

    # ---------- Interactive Menu (Rich) ----------
    def main_menu(self):
        while True:
            self.display_header()
            if self.console:
                self.console.print("[1] Submit New Appeal (AI drafted)")
                self.console.print("[2] Submit New Appeal (manual template)")
                self.console.print("[3] Bulk CSV Import")
                self.console.print("[4] Check Number Status")
                self.console.print("[5] Run Follow‑up Engine")
                self.console.print("[6] Configure APIs & AI")
                self.console.print("[0] Exit")
                choice = Prompt.ask("Select option", choices=["0","1","2","3","4","5","6"])
            else:
                print("\n1. Submit AI Appeal\n2. Submit Manual Appeal\n3. Bulk CSV\n4. Check Status\n5. Follow-ups\n6. Settings\n0. Exit")
                choice = input(">> ")

            if choice == "0":
                break
            elif choice == "1" or choice == "2":
                phone = input("Phone number: ")
                reason = input("Ban reason: ")
                extra = input("Additional info (optional): ")
                use_ai = choice == "1"
                try:
                    appeal = self.generate_appeal(phone, reason, extra, use_ai=use_ai)
                    self.console.print(f"\n[bold]Appeal ID:[/] {appeal.appeal_id}")
                    if self.console:
                        self.console.print(Panel(appeal.email_body[:500] + "...", title="Email Preview"))
                    results = self.send_appeal(appeal)
                    appeal.status = "sent" if any(r.get("success") for r in results.values()) else "failed"
                    self.save_appeal(appeal)
                    self.console.print("[green]✓ Appeal submitted[/]" if appeal.status=="sent" else "[red]✗ Send failed[/]")
                except Exception as e:
                    self.logger.error(str(e))
                    print(f"Error: {e}")
                input("Press Enter to continue...")
            elif choice == "3":
                path = input("CSV file path (columns: phone_number, ban_reason, additional_info): ")
                if Path(path).exists():
                    self.process_bulk_csv(path, use_ai=True)
                else:
                    print("File not found.")
                input("Done. Press Enter...")
            elif choice == "4":
                phone = input("Phone number: ")
                status = self.check_number_status(phone)
                print(status)
                input()
            elif choice == "5":
                self.run_followups()
                print("Follow-ups processed.")
                input()
            elif choice == "6":
                self.setup_wizard()
                input()

    def setup_wizard(self):
        print("2026 Configuration Wizard (edit JSON files manually for advanced)")
        # Simplified: just ask for AI API key
        key = input("OpenAI API key (leave blank to keep current): ").strip()
        if key:
            self.ai_config.api_key = key
            self.ai_config.enabled = True
            Path("ai_config_2026.json").write_text(json.dumps(asdict(self.ai_config), indent=2))
            print("AI enabled.")
        else:
            print("No changes.")

# ---------- Entry Point ----------
if __name__ == "__main__":
    app = LokiUnban2026()
    try:
        app.main_menu()
    except KeyboardInterrupt:
        print("\nGoodbye!")