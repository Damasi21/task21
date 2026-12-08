#!/bin/sh
set -eu
case " ${RENEWED_DOMAINS:-} " in
  *" app.task21.com.br "*)
    nginx -t
    systemctl reload nginx
    ;;
esac
