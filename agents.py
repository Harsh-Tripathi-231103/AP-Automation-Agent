import pytesseract
from PIL import Image
import spacy
import datetime
import os
import PyPDF2
import re

# Load NLP model
nlp = spacy.load("en_core_web_sm")

# -------------------- Utility --------------------
def extract_text_from_pdf(pdf_path):
    text = ""
    try:
        with open(pdf_path, 'rb') as file:
            reader = PyPDF2.PdfReader(file)
            for page in reader.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
    except Exception as e:
        print(f"Error extracting text from PDF: {e}")
    return text

# -------------------- Agent System --------------------
AGENTS = {}

def register_agent(agent):
    AGENTS[agent.name] = agent

def send_message(agent_name, message):
    if agent_name in AGENTS:
        return AGENTS[agent_name].run(message)
    else:
        print(f"[ERROR] Agent {agent_name} not registered.")
        return None

class Agent:
    def __init__(self, name):
        self.name = name

    def log(self, msg):
        print(f"[{self.name}] {msg}")

    def send_message(self, agent_name, message):
        self.log(f"Sending message to {agent_name}: {message}")
        return send_message(agent_name, message)

    def run(self, input_data):
        raise NotImplementedError("Each agent must implement its own run method.")

# -------------------- Specific Agents --------------------
class InvoiceAgent(Agent):
    """
    Reads an invoice file (PDF or image), extracts text,
    and sends the text to the ExtractionAgent.
    """
    def run(self, invoice_path):
        self.log(f"Processing invoice file: {invoice_path}")
        extracted_text = ""
        if invoice_path.lower().endswith(".pdf"):
            extracted_text = extract_text_from_pdf(invoice_path)
        elif invoice_path.lower().endswith((".png", ".jpg", ".jpeg")):
            try:
                image = Image.open(invoice_path)
                extracted_text = pytesseract.image_to_string(image)
            except Exception as e:
                self.log(f"Error during OCR: {e}")
        else:
            self.log("Unsupported file type.")

        if extracted_text:
            self.log("Text extraction complete.")
        else:
            self.log("No text extracted.")

        # Pass dict to ExtractionAgent
        return self.send_message("ExtractionAgent", {"invoice_text": extracted_text})


class ExtractionAgent(Agent):
    def run(self, message):
        if not isinstance(message, dict):
            raise TypeError(f"ExtractionAgent expected dict, got {type(message)}")

        invoice_text = message.get("invoice_text", "")
        self.log("Starting data extraction from text.")
        doc = nlp(invoice_text)

        vendor = next((ent.text for ent in doc.ents if ent.label_ == "ORG"), "Unknown Vendor")
        amount = next((ent.text for ent in doc.ents if ent.label_ == "MONEY"), "$0")
        invoice_number = "INV-12345"
        due_date = "2025-05-15"

        structured_data = {
            "vendor": vendor,
            "invoice_number": invoice_number,
            "amount": amount,
            "due_date": due_date
        }
        self.log(f"Extraction complete: {structured_data}")
        return structured_data


class ValidationAgent(Agent):
    def run(self, message):
        if not isinstance(message, dict):
            raise TypeError(f"ValidationAgent expected dict, got {type(message)}")

        invoice_data = message.get("invoice_data", {})
        self.log("Starting validation.")
        validation_result = self.validate(invoice_data)

        if validation_result == "valid":
            self.log("Invoice validated successfully. Approving payment.")
            return self.send_message("PaymentAgent", {"invoice_data": invoice_data})

        elif validation_result == "amount_exceeds_po":
            self.log("❌ Amount greater than PO amount. Routing to purchase for clarification")
            return {"status": "failed", "reason": "amount_exceeds_po", "data": invoice_data}

        else:
            self.log("❌ Invoice validation failed. Payment not approved.")
            return {"status": "failed", "reason": "invalid", "data": invoice_data}

    def validate(self, data):
        amount_str = data.get("amount", "$0")

        # Clean amount string to float
        clean_str = re.sub(r"[^\d,\.]", "", amount_str)
        if "," in clean_str and "." not in clean_str:
            clean_str = clean_str.replace(",", ".")

        try:
            amount = float(clean_str)
        except ValueError:
            self.log(f"Amount conversion failed for cleaned value: {clean_str}")
            return "invalid"

        # Simulate a predefined PO amount (e.g., $1500)
        po_amount = 1500.00
        if amount > po_amount:
            return "amount_exceeds_po"

        # Validate due date
        try:
            due_date = datetime.datetime.strptime(data.get("due_date", "1970-01-01"), "%Y-%m-%d")
            cutoff_date = datetime.datetime(2022, 12, 31)
            if due_date <= cutoff_date:
                self.log("Due date is before the acceptable threshold.")
                return "invalid"
        except Exception as e:
            self.log(f"Due date parsing error: {e}")
            return "invalid"

        if 0 < amount < 2000:
            return "valid"
        else:
            self.log("Amount is not valid")
            return "invalid"


class PaymentAgent(Agent):
    def run(self, message):
        if not isinstance(message, dict):
            raise TypeError(f"PaymentAgent expected dict, got {type(message)}")

        invoice_data = message.get("invoice_data", {})
        self.log(f"Processing payment for invoice: {invoice_data.get('invoice_number')}")
        self.log(f"Payment processed successfully for vendor {invoice_data.get('vendor')}.")
        return {"status": "success", "data": invoice_data}
