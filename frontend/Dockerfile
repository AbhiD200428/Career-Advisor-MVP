FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY app.py /app/app.py
ENV API_URL=http://backend:8080
# Cloud Run provides PORT env (default 8080). Use it.
EXPOSE 8080
CMD ["sh","-c","streamlit run app.py --server.port=$PORT --server.address=0.0.0.0"]
