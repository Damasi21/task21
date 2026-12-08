# Task21 em produção

Aplicação Django/Gunicorn e PostgreSQL em containers separados dos sistemas existentes.
O serviço web publica somente 127.0.0.1:8021, atrás do Nginx do servidor.

## Instalação

Clone em `/opt/task21`, copie `deploy/.env.example` para `deploy/.env` e preencha
segredo aleatório, senha de banco, domínio e origem HTTPS. Não publique esse arquivo.
Crie `shared/media` e `shared/staticfiles` com permissão de escrita para UID 10001;
copie os ícones e uploads para `shared/media` antes de iniciar o serviço.

```sh
docker compose -f deploy/compose.yml --env-file deploy/.env build
docker compose -f deploy/compose.yml --env-file deploy/.env up -d db
docker compose -f deploy/compose.yml --env-file deploy/.env run --rm web python manage.py migrate --noinput
docker compose -f deploy/compose.yml --env-file deploy/.env run --rm web python manage.py collectstatic --noinput
docker compose -f deploy/compose.yml --env-file deploy/.env up -d web
```

Instale somente o virtual host `app.task21.com.br` no Nginx. Após o DNS apontar ao
servidor, emita o certificado TLS e habilite os locais de proxy/static/media do
arquivo de exemplo. Preserve todos os outros virtual hosts. O código confia em
X-Forwarded-Proto fornecido pelo Nginx; não exponha a porta 8021 publicamente.

Antes de atualizar: faça backup do PostgreSQL, arquivos media e `.env`. Atualize
com `git pull --ff-only`, reconstrua a imagem, aplique migrações, collectstatic e
reinicie apenas o serviço web do projeto task21. Não use `docker system prune`,
`down -v` nem comandos globais que afetem outras aplicações ou bancos.

Para importar dados locais, exporte uma cópia consistente do SQLite com
`dumpdata --natural-foreign --natural-primary --exclude contenttypes --exclude auth.permission --exclude sessions.session --exclude admin.logentry`,
e carregue com `loaddata` num banco Task21 novo. Nunca comite fixtures reais.
