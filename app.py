import streamlit as st
import json
import os
from pathlib import Path
from dotenv import load_dotenv
from google import genai
import base64

# Load environment variables
load_dotenv()

# Initialize Gemini client
@st.cache_resource
def get_gemini_client():
    api_key = os.getenv('GEMINI_API_KEY')
    if not api_key:
        st.error("GEMINI_API_KEY not found in .env file")
        return None
    return genai.Client(api_key=api_key)

def encode_pdf(pdf_path):
    """Encode PDF file to base64"""
    with open(pdf_path, 'rb') as f:
        return base64.b64encode(f.read()).decode('utf-8')

def parse_pdf_with_gemini(pdf_path, client):
    """Parse PDF using Gemini and extract structured data"""
    
    prompt = """Analyze this annual report PDF and extract leads for data analytics and data engineering opportunities.

For each opportunity you identify, extract:
1. company: The company name
2. opportunity_description: A detailed description of the data analytics or data engineering opportunity (e.g., mentions of data modernization, analytics initiatives, digital transformation, data infrastructure needs, business intelligence projects, etc.)
3. annual_report_year: The year of the annual report

Return ONLY a valid JSON array with this exact structure:
[
  {
    "company": "Company Name",
    "opportunity_description": "Description of the opportunity",
    "annual_report_year": "2024"
  }
]

If no clear data analytics/engineering opportunities are found, return an empty array: []

Focus on:
- Digital transformation initiatives
- Data infrastructure investments
- Analytics and business intelligence projects
- Cloud migration plans
- Data modernization efforts
- Technology upgrades involving data systems
- Mentions of data challenges or needs"""

    try:
        # Read and encode PDF file
        with open(pdf_path, 'rb') as f:
            pdf_data = base64.b64encode(f.read()).decode('utf-8')
        
        # Generate content with inline data
        response = client.models.generate_content(
            model="gemini-2.0-flash-exp",
            contents=[
                {
                    "role": "user",
                    "parts": [
                        {"text": prompt},
                        {
                            "inline_data": {
                                "mime_type": "application/pdf",
                                "data": pdf_data
                            }
                        }
                    ]
                }
            ]
        )
        
        # Clean the response text
        response_text = response.text.strip()
        
        # Remove markdown code blocks if present
        if response_text.startswith('```json'):
            response_text = response_text[7:]
        if response_text.startswith('```'):
            response_text = response_text[3:]
        if response_text.endswith('```'):
            response_text = response_text[:-3]
        
        response_text = response_text.strip()
        
        # Parse JSON
        leads = json.loads(response_text)
        
        return leads, None
        
    except json.JSONDecodeError as e:
        return None, f"Failed to parse JSON response: {str(e)}\nResponse: {response_text[:500]}"
    except Exception as e:
        return None, f"Error processing PDF: {str(e)}"

def main():
    st.set_page_config(page_title="Leads Generation System", layout="wide")
    
    st.title("📊 Leads Generation System")
    st.markdown("**Extract data analytics and engineering opportunities from annual reports**")
    
    # Initialize Gemini client
    client = get_gemini_client()
    
    if not client:
        st.stop()
    
    # Sidebar for PDF selection
    st.sidebar.header("PDF Files")
    
    # Get PDF files from current directory
    pdf_files = list(Path('.').glob('*.pdf'))
    
    if not pdf_files:
        st.warning("No PDF files found in the current directory. Please add PDF files to the LEADS_GENERATION_PROTOTYPE folder.")
        st.stop()
    
    # Display available PDFs
    st.sidebar.write(f"Found {len(pdf_files)} PDF file(s)")
    
    selected_pdfs = []
    for pdf in pdf_files:
        if st.sidebar.checkbox(pdf.name, key=pdf.name):
            selected_pdfs.append(pdf)
    
    # Process button
    if st.sidebar.button("🔍 Extract Leads", type="primary"):
        if not selected_pdfs:
            st.warning("Please select at least one PDF file to process.")
        else:
            all_leads = []
            
            # Process each selected PDF
            for pdf_path in selected_pdfs:
                with st.spinner(f"Processing {pdf_path.name}..."):
                    leads, error = parse_pdf_with_gemini(pdf_path, client)
                    
                    if error:
                        st.error(f"**{pdf_path.name}**: {error}")
                    elif leads:
                        all_leads.extend(leads)
                        st.success(f"**{pdf_path.name}**: Found {len(leads)} lead(s)")
                    else:
                        st.info(f"**{pdf_path.name}**: No leads found")
            
            # Store in session state
            if all_leads:
                st.session_state['leads'] = all_leads
    
    # Display results
    st.markdown("---")
    st.header("📋 Extracted Leads")
    
    if 'leads' in st.session_state and st.session_state['leads']:
        leads = st.session_state['leads']
        
        # Summary metrics
        col1, col2, col3 = st.columns(3)
        col1.metric("Total Leads", len(leads))
        col2.metric("Unique Companies", len(set(lead['company'] for lead in leads)))
        col3.metric("Report Years", len(set(lead['annual_report_year'] for lead in leads)))
        
        st.markdown("---")
        
        # Display each lead as a card
        for idx, lead in enumerate(leads, 1):
            with st.expander(f"**Lead #{idx}: {lead['company']}** ({lead['annual_report_year']})", expanded=True):
                st.markdown(f"**Company:** {lead['company']}")
                st.markdown(f"**Year:** {lead['annual_report_year']}")
                st.markdown(f"**Opportunity Description:**")
                st.write(lead['opportunity_description'])
                
                # Action buttons
                col1, col2 = st.columns([1, 5])
                with col1:
                    if st.button("📋 Copy", key=f"copy_{idx}"):
                        st.toast("Lead details copied!")
                with col2:
                    if st.button("✓ Mark as Contacted", key=f"contact_{idx}"):
                        st.toast("Lead marked as contacted!")
        
        # Export functionality
        st.markdown("---")
        if st.button("💾 Export to JSON"):
            json_str = json.dumps(leads, indent=2)
            st.download_button(
                label="Download JSON",
                data=json_str,
                file_name="leads_export.json",
                mime="application/json"
            )
    else:
        st.info("👈 Select PDF files from the sidebar and click 'Extract Leads' to begin.")
        
        # Display example
        st.markdown("### Example Output")
        st.json([
            {
                "company": "Example Corp",
                "opportunity_description": "Company is investing $50M in cloud data infrastructure modernization and implementing new analytics platform",
                "annual_report_year": "2024"
            }
        ])

if __name__ == "__main__":
    main()