import streamlit as st
import time
from agents import InvoiceAgent, ExtractionAgent, ValidationAgent, PaymentAgent, register_agent

# Register agents
invoice_agent = InvoiceAgent(name="InvoiceAgent")
extraction_agent = ExtractionAgent(name="ExtractionAgent")
validation_agent = ValidationAgent(name="ValidationAgent")
payment_agent = PaymentAgent(name="PaymentAgent")

register_agent(invoice_agent)
register_agent(extraction_agent)
register_agent(validation_agent)
register_agent(payment_agent)

st.set_page_config(layout="wide")

col1, col2, col3 = st.columns([1, 6, 1])
with col1:
    st.image("#imagebanner", width=120)
with col2:
    st.markdown("<h1 style='text-align:center; color:black;'>AP Automation Agent</h1>", unsafe_allow_html=True)

st.markdown(
    """
    <style>
        .stApp { background-color: white; }
        .stCard, .stMarkdown, .stDataFrame, .stFileUploader, .stButton, .stAlert {
            background-color: white !important; box-shadow: none !important; border: none !important;
        }
        [data-testid="stVerticalBlock"] {
            background-color: white !important; box-shadow: none !important; border: none !important;
        }
    </style>
    """,
    unsafe_allow_html=True
)

# Session state
for key, default in {
    "progress": 0, "file_path": None, "extracted": None,
    "approved": False, "paid": False, "trigger_payment": False
}.items():
    if key not in st.session_state:
        st.session_state[key] = default

progress_bar = st.progress(st.session_state.progress)
cols = st.columns(4)

# ------------------- CARD 1 -------------------
with cols[0]:
    uploaded_file = st.file_uploader("📂 Upload Invoice", type=["pdf", "png", "jpg", "jpeg"])
    if uploaded_file and st.button("▶ Play"):
        file_path = "uploaded_invoice.pdf"
        with open(file_path, "wb") as f:
            f.write(uploaded_file.read())
        st.session_state.file_path = file_path
        st.session_state.progress = 25
        progress_bar.progress(st.session_state.progress)
        st.success("✅ File Uploaded")

# ------------------- CARD 2 -------------------
with cols[1]:
    if st.session_state.file_path and st.button("🔍 Extract Data"):
        log_box = st.empty()
        for log in ["⏳ Extracting text...", "🔎 Running NLP...", "✅ Extraction Done."]:
            log_box.info(log)
            time.sleep(1)
        result = invoice_agent.run(st.session_state.file_path)
        st.session_state.extracted = result
        st.session_state.progress = 50
        progress_bar.progress(st.session_state.progress)
        if result:
            st.write(f"**From:** {result.get('vendor','N/A')}")
            st.write(f"**Amount:** {result.get('amount','N/A')}")
            st.write(f"**Due Date:** {result.get('due_date','N/A')}")

# ------------------- CARD 3 -------------------
with cols[2]:
    if st.session_state.extracted and st.button("✅ Approve Invoice"):
        log_box = st.empty()
        for log in ["⏳ Validating...", "📋 Checking vendor details...", "📋 Checking amount...", "📋 Checking due date..."]:
            log_box.info(log)
            time.sleep(1)

        val_result = validation_agent.run({"invoice_data": st.session_state.extracted})

        if val_result and val_result.get("status") == "success":
            st.session_state.approved = True
            st.session_state.progress = 75
            progress_bar.progress(st.session_state.progress)
            st.success("✅ Invoice Approved")
            st.info("⏳ Payment will be executed automatically...")
            st.session_state.trigger_payment = True

        else:
            # Always show agent's own message
            st.error(val_result.get("message", "❌ Amount greater than PO amount. Routing to purchase for clarification."))
            st.session_state.trigger_payment = False

# ------------------- CARD 4 -------------------
with cols[3]:
    if st.session_state.get("trigger_payment") and not st.session_state.paid:
        log_box = st.empty()
        for log in ["⏳ Processing Payment...", "🏦 Connecting to Bank API...", "💳 Executing Transfer..."]:
            log_box.info(log)
            time.sleep(1)

        pay_result = payment_agent.run({"invoice_data": st.session_state.extracted})
        if pay_result and pay_result.get("status") == "success":
            st.session_state.paid = True
            st.session_state.progress = 100
            progress_bar.progress(st.session_state.progress)
            st.success("✅ Payment Done")
        else:
            st.error("❌ Payment Blocked")

    elif st.session_state.paid:
        st.success("✅ Payment Done")
    elif st.session_state.approved:
        st.warning("⚠ Payment in progress...")
    else:
        st.info("💤 Payment Not Started")
