FROM python:3.11-slim
WORKDIR /srv
COPY backend/requirements.txt /srv/requirements.txt
RUN pip install -r /srv/requirements.txt
COPY backend/app /srv/app
COPY data /srv/data
ENV PORT=8080
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8080"]
