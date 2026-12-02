FROM python:3.12-slim

WORKDIR /app

ADD ./requirements.txt /app/requirements.txt
RUN pip install -r /app/requirements.txt

ADD traits_builder /app/traits_builder
ADD traits.yaml /app/traits_builder/traits.yaml

EXPOSE 7860
CMD ["uvicorn", "traits_builder.run:app", "--host", "0.0.0.0", "--port", "7860"]
