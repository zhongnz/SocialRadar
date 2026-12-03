FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY xhscrawler ./xhscrawler
COPY weekly_app.py app.py ./
COPY .streamlit ./.streamlit
RUN mkdir -p /app/data
EXPOSE 8501
CMD ["python","-m","streamlit","run","weekly_app.py","--server.address=0.0.0.0"]
