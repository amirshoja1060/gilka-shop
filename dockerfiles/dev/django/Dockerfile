FROM  docker-mirror.liara.ir/python:3.12-slim

LABEL maintainer="shoja.juta@gmail.com"

ENV PYTHONUNBUFFERED=1

WORKDIR usr/src/app

COPY ./requirements.txt .

RUN pip install --upgrade pip && pip install -r requirements.txt

COPY ./core .
