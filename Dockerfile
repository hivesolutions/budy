FROM python:3.14-alpine

LABEL version="1.0"
LABEL maintainer="Hive Solutions <development@hive.pt>"

EXPOSE 8080

ENV LEVEL=INFO
ENV SERVER=netius
ENV SERVER_ENCODING=gzip
ENV HOST=0.0.0.0
ENV PORT=8080
ENV MONGOHQ_URL=mongodb://localhost
ENV PYTHONPATH=/src

ADD requirements.txt /
ADD extra.txt /
ADD src /src

RUN pip3 install --no-cache-dir -r /requirements.txt && pip3 install --no-cache-dir -r /extra.txt && pip3 install --no-cache-dir --upgrade netius

RUN addgroup -S -g 10001 budy && \
    adduser -S -u 10001 -G budy -h /src -H -s /sbin/nologin budy && \
    chown -R budy:budy /src
WORKDIR /src
USER budy

CMD ["/usr/local/bin/python3", "/src/budy/main.py"]
