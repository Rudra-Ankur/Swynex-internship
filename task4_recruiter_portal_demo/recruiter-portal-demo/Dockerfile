# Optional container for the demo (synthetic data only). Not run during QA.
FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir fastapi uvicorn
COPY app app
COPY dashboard dashboard
COPY data data
ENV CANDIDATE_DB=/tmp/demo.db
EXPOSE 8000
# set RECRUITER_TOKEN at run time:  docker run -p 8000:8000 -e RECRUITER_TOKEN=choose-a-token portal-demo
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
