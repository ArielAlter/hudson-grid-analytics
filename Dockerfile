FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home dashboard
COPY --chown=dashboard:dashboard . .
USER dashboard
EXPOSE 8501
CMD ["streamlit","run","app/Home.py","--server.address=0.0.0.0","--server.headless=true"]

