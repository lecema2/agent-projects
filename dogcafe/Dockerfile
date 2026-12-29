FROM python:3.12-slim AS base
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1
WORKDIR /srv/cafe
RUN mkdir /data && touch /data/.init && chown 10001:10001 /data
COPY calculator.py ./
USER 10001:10001

FROM base AS formula
ENTRYPOINT ["python","-I","-S","/srv/cafe/calculator.py"]

FROM base AS app
COPY *.py *.html *.js demo.csv workflow.json ./
ENV CAFE_CONTAINER=1 CAFE_DB=/data/cafe.sqlite
EXPOSE 8721
CMD ["python","app.py"]

