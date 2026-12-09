# W2-I1 (D82 92): runs the test suite in a clean Python 3.14.10 image. Build and run:
#   docker build -t hockey-goalie-xg-tests . && docker run --rm hockey-goalie-xg-tests
FROM python:3.14.10-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
CMD ["python", "-m", "pytest", "-q"]
