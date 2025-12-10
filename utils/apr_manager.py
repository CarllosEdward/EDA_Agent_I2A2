import pdfplumber
import pypdfium2 as pdfium
import os
import base64
from PIL import Image
import io
import json
from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI
from langchain_groq import ChatGroq
from utils.config import Config

class APRManager:
    def __init__(self, llm_provider="openai", model_name="gpt-4o"):
        self.llm_provider = llm_provider
        self.model_name = model_name

    def _get_llm(self):
        # We need a vision-capable model
        if self.llm_provider == "openai":
            return ChatOpenAI(
                model="gpt-4o", # Enforce gpt-4o for vision
                api_key=Config.OPENAI_API_KEY,
                max_tokens=4000
            )
        elif self.llm_provider == "gemini":
             # Fallback to OpenAI compatible interface or specific Gemini implementation
             # Assuming Config has GOOGLE_API_KEY
             return ChatOpenAI(
                model="gemini-1.5-flash",
                api_key=Config.GOOGLE_API_KEY,
                base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
                max_tokens=4000
             )
        else:
            # Fallback for Groq (LLaVA maybe?) or just default to OpenAI if configured
            if Config.OPENAI_API_KEY:
                return ChatOpenAI(model="gpt-4o", api_key=Config.OPENAI_API_KEY)
            raise ValueError("Vision capabilities require OpenAI or Gemini")

    def extract_text_pdf(self, file_path):
        """Extract text from digital PDF using pdfplumber"""
        text = ""
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                text += page.extract_text() + "\n"
        return text

    def pdf_to_images(self, file_path):
        """Convert PDF pages to base64 images"""
        pdf = pdfium.PdfDocument(file_path)
        images = []
        for i in range(len(pdf)):
            page = pdf[i]
            bitmap = page.render(scale=2)
            pil_image = bitmap.to_pil()

            buffered = io.BytesIO()
            pil_image.save(buffered, format="JPEG")
            img_str = base64.b64encode(buffered.getvalue()).decode("utf-8")
            images.append(img_str)
        return images

    def process_apr(self, file_path, original_filename):
        """
        Process the APR file.
        Strategy:
        1. Try to detect if it is digital text.
        2. If digital, extract text and parse with LLM.
        3. If scanned, convert to images and parse with Vision LLM.
        """

        # Check if digital
        raw_text = self.extract_text_pdf(file_path)

        # Heuristic: If we extracted a reasonable amount of text, it's digital
        if len(raw_text) > 100:
            print("Detected Digital PDF")
            return self._extract_data_from_text(raw_text, original_filename)
        else:
            print("Detected Scanned PDF/Image")
            return self._extract_data_from_images(file_path, original_filename)

    def _get_extraction_prompt(self):
        return """
        Você é um especialista em segurança do trabalho e processamento de documentos.
        Sua tarefa é extrair informações estruturadas deste formulário de APR (Análise Preliminar de Risco).

        Extraia os seguintes campos e retorne EXCLUSIVAMENTE um objeto JSON:

        {
            "revision": "Revisão do documento",
            "date": "Data do documento (dd/mm/yyyy)",
            "action_type": "Tipo de ação marcada (ex: Parada Programada, Rotina, etc)",
            "description": "Descrição do serviço/atividade",
            "executing_company": "Empresa executante",
            "start_date": "Data de início",
            "end_date": "Data de conclusão",
            "location": "Local do serviço",
            "area_management": "Gerência da área",
            "os_number": "Número da OS",
            "risks_and_measures": [
                {
                    "step": "Etapa do serviço",
                    "risks": "Riscos identificados",
                    "measures": "Medidas de prevenção"
                }
            ],
            "team": [
                {
                    "name": "Nome do executante",
                    "id": "Matrícula/ID"
                }
            ],
            "general_recommendations": "Recomendações gerais ou notas",
        }

        Se um campo estiver vazio ou ilegível, use null ou string vazia.
        Para as listas (risks_and_measures, team), extraia todas as linhas encontradas.
        """

    def _extract_data_from_text(self, text, original_filename):
        llm = self._get_llm()

        prompt = self._get_extraction_prompt()

        messages = [
            HumanMessage(content=f"{prompt}\n\nCONTEÚDO DO DOCUMENTO:\n{text}")
        ]

        response = llm.invoke(messages)
        content = response.content.replace('```json', '').replace('```', '').strip()

        try:
            data = json.loads(content)
            data['original_filename'] = original_filename
            return data
        except json.JSONDecodeError:
            # Fallback or retry logic could go here
            print("Error decoding JSON from LLM response")
            return None

    def _extract_data_from_images(self, file_path, original_filename):
        llm = self._get_llm()
        images = self.pdf_to_images(file_path)

        # For simplicity, we'll take the first 2 pages as APRs usually fit there,
        # or we might need to iterate. The example shows 24 pages (many APRs).
        # Let's handle the first APR found (usually first 1-2 pages).
        # We will combine the first 2 images for the prompt.

        images_to_process = images[:2]

        content_parts = [{"type": "text", "text": self._get_extraction_prompt()}]

        for img_str in images_to_process:
            content_parts.append({
                "type": "image_url",
                "image_url": {"url": f"data:image/jpeg;base64,{img_str}"}
            })

        messages = [HumanMessage(content=content_parts)]

        response = llm.invoke(messages)
        content = response.content.replace('```json', '').replace('```', '').strip()

        try:
            data = json.loads(content)
            data['original_filename'] = original_filename
            return data
        except json.JSONDecodeError:
            print("Error decoding JSON from LLM response")
            print(content)
            return None
