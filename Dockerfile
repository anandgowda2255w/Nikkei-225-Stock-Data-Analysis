FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m lab && mkdir data && chown lab data
COPY app.py .
COPY nikkei nikkei
COPY results results
COPY .streamlit .streamlit
ENV STREAMLIT_BROWSER_GATHER_USAGE_STATS=false
USER lab
EXPOSE 8501
CMD ["streamlit","run","app.py","--server.address=0.0.0.0","--server.headless=true"]
