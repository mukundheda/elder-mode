FROM python:3.12-slim
WORKDIR /app
COPY brain ./brain
COPY tests ./tests
RUN python -m unittest discover -s tests
EXPOSE 8787
CMD ["python", "-m", "brain.server"]
