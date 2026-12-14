# Plataforma Comercial Django

Estrutura inicial para uma plataforma comercial multiempresa com Django, PostgreSQL, templates, arquivos estaticos e media.

## Mapa de clientes

O menu Mapa usa Leaflet 1.9.4, agrupamento de pinos e tiles do OpenStreetMap.
Todos os clientes ativos da empresa selecionada entram no mapa ou na lista de
pendentes, sem o limite de 100 registros da listagem. Vendedor, segmento e status
podem ser combinados nos filtros. Pinos no mesmo endereço podem ser separados
ao ampliar o agrupamento.

Coordenadas são consultadas no Photon ao completar/alterar o endereço ou salvar,
e também pelo botão Localizar endereço. A consulta envia somente os campos de
endereço. Resultados são armazenados por 30 dias em `.cache/geocoding`, com
espaçamento mínimo de 1,1 segundo entre consultas em cada processo do servidor.
Não há consultas em lote ao abrir o mapa. Coordenadas manuais são aceitas.
Se o endereço não for localizado, o cliente continua salvo como pendente.

`GEOCODING_URL` e `MAP_TILE_URL` permitem trocar os provedores no ambiente.
Os serviços públicos são gratuitos, dependem de internet e não garantem
disponibilidade. Para múltiplos processos/servidores ou grande volume, centralize
a fila de consultas ou hospede o Photon. Preserve a atribuição e a política de
referência configuradas para os tiles.

Referências: https://github.com/komoot/photon e
https://operations.osmfoundation.org/policies/tiles/.

## Estrutura

- `config/`: configuracao do projeto Django.
- `apps/`: apps de dominio separados por modulo.
- `templates/`: templates globais.
- `static/`: CSS, JS, imagens e icones.
- `media/`: arquivos enviados ou gerados pela aplicacao.
- `scripts/`: automacoes auxiliares.

## Primeiros passos

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver 127.0.0.1:8021
```

Configure o PostgreSQL conforme as variaveis do `.env.example`.

Para rodar rapidamente enquanto o PostgreSQL local ainda nao estiver configurado, crie um `.env` com:

```env
DJANGO_SECRET_KEY=local-development-key
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
DATABASE_ENGINE=sqlite
SQLITE_NAME=db.sqlite3
CSRF_TRUSTED_ORIGINS=http://localhost:8021,http://127.0.0.1:8021
```

Se preferir usar Docker para o banco:

```bash
docker compose up -d
python manage.py migrate
python manage.py runserver 127.0.0.1:8021
```



## Cadastros e visão 360º

- `/clientes/`: cadastro, redes sociais e acesso à visão 360º por cliente.
- `/produtos/` e `/servicos/`: listagens com busca e paginação, criação e edição.
- `/tarefas/`: central de tarefas com busca, situação e filtro de responsável atual.
- `/configuracoes/parametro/omie/`: importação manual de clientes, produtos e serviços, com progresso por página.

A importação atualiza somente os campos mapeados do ERP. No cliente, LinkedIn,
Instagram, WhatsApp, observações, vendedor, segmento, grupos e etiquetas existentes
são preservados; a etiqueta Cliente é adicionada. Produtos e serviços são vinculados
pelo código remoto e conexão, sem associar automaticamente registros locais por nome.
Nome, descrição e preço vêm do Omie; imagem, categoria e estimativa de horas locais
são preservadas. Inativos do catálogo ficam fora das listagens. Não há exportação ao
ERP nem sincronização agendada nesta etapa. A importação avança enquanto a tela
permanece aberta e pode continuar um trabalho pendente ao reabrir a configuração.

A visão 360º reúne cadastro, redes sociais, contatos, negociações, propostas,
tarefas e as 100 interações mais recentes já registradas. Dados financeiros e
indicadores do painel inicial ainda não fazem parte desta entrega.


### Navegação e indicadores por cliente

O duplo clique (ou Enter na linha) abre a edição em `/clientes/`, e abre o painel
em `/clientes/visao-360/`. Na seleção 360 não há ações de edição na linha.
O painel usa todos os registros ativos do cliente, sem recorte de período.
Propostas feitas inclui rascunhos; valores fechados e perdidos são calculados
pelo campo de situação `stage` da negociação (`won` e `lost`), não pelo nome
customizável da coluna do Kanban. O total inclui negociações abertas e encerradas.
O resultado das tarefas é separado da conclusão: efetiva significa objetivo
atingido; não efetiva significa objetivo não atingido. Tarefas antigas não são
classificadas automaticamente. Ao reabrir uma tarefa, o resultado é limpo.


### Registro de tarefas

O mesmo formulário atende a central e as negociações: data e horário separados,
urgência, tipo (ligação, WhatsApp, e-mail, presencial) e resultado. Sem resposta e
ocupado contam como não efetivos no painel 360 quando a tarefa está concluída.
Salvar mantém a situação escolhida; concluir marca a tarefa como concluída e
registra a data de conclusão; agendar nova tarefa salva o registro atual e abre
uma tarefa nova com o mesmo cliente e negociação. Um resultado pode ser salvo
antes de concluir, mas só entra nos indicadores de efetividade após a conclusão.
Os tipos de tarefas antigas permanecem não informados até serem classificados.


### Ditado na descrição das tarefas

O botão Ditar descrição usa SpeechRecognition/webkitSpeechRecognition do navegador
em pt-BR, mediante ação do usuário e permissão do microfone. Precisa de HTTPS
(ou localhost), navegador compatível e disponibilidade do serviço de reconhecimento.
O navegador pode processar o áudio externamente; o Task 21 não grava nem armazena
arquivos de áudio. Apenas o texto confirmado é acrescentado à descrição, sem substituir
o texto anterior; palavras provisórias ficam separadas. A tarefa só é gravada pelo
fluxo normal de salvar/concluir/agendar. Se houver ditado ativo, o envio aguarda a
finalização; se não houver resposta em cinco segundos, pede revisão e novo clique.
Não há chave de API nem serviço de transcrição próprio configurado nesta etapa.

Teste da integração de voz (serviço simulado, sem uso do microfone):
`node --test scripts/tests/task-dictation.test.cjs`.


### Visão 360º por cliente e por grupo

A entrada `/clientes/visao-360/` permite alternar entre Clientes e Grupos.
`/clientes/visao-360/grupos/` lista os grupos ativos da empresa selecionada.
O painel do grupo considera somente clientes atualmente vinculados, com
cadastro ativo (não excluído), e registros ativos pertencentes à mesma empresa.
O status comercial do cliente não elimina seus registros da consolidação.
Negociações, propostas e tarefas são agregadas separadamente para não multiplicar
totais com os contatos ou as demais relações. Os detalhes identificam o cliente
que originou cada registro e permitem abrir sua visão individual.

O histórico continua associado ao cliente. Trocar `Customer.group` altera
imediatamente o escopo dos painéis antigo e novo, incluindo todo o histórico
desse cliente, sem copiar registros nem congelar uma associação ao grupo anterior.
O histórico de interações mostra os 100 registros mais recentes no escopo.

### Cadastro de produtos

A rota `/produtos/` apresenta a lista com busca por código, descrição e família,
miniaturas e abertura do cadastro por duplo clique ou Enter. O botão Incluir abre
um formulário com duas abas: Informações principais e Tributos e Outras características.
Código, descrição, unidade e valor são obrigatórios no formulário; o valor não
aceita números negativos. Foto e campos tributários são opcionais.
Os campos existentes `name`, `category` e `description` continuam armazenando,
respectivamente, descrição, família e características, preservando os cadastros.
Os códigos fiscais são textos para preservar zeros iniciais. A unidade dos
produtos antigos fica vazia até ser preenchida no próximo salvamento.

### Cadastro de propostas

A rota `/propostas/` lista propostas da empresa selecionada, com busca por número
ou cliente, botão Incluir e edição por duplo clique ou Enter. O formulário reúne
cliente, vendedor atual do cliente, forma de pagamento e totais de produtos,
serviços e geral, com abas Produtos, Serviços, Frete, Informações adicionais e
Observações. Itens podem vir do catálogo ou ter descrição manual; quantidade e
preço são editáveis. O total é recalculado no servidor com Decimal, arredondando
cada linha em centavos: produtos + serviços + frete - desconto. Totais enviados
pelo navegador não são aceitos como fonte. Cada conjunto admite até 200 itens.
Os códigos de novas propostas são gerados automaticamente. As associações e a
edição dos itens são restritas à empresa e à proposta; o salvamento é atômico.

### Parâmetros de propostas

Configurações → Propostas permite definir o próximo número sequencial por
empresa e manter condições de pagamento (incluir, editar e excluir da lista).
A reserva de números ocorre dentro da transação de salvamento, serializada
por empresa, e considera números já existentes. Os códigos antigos são
preservados. A condição selecionada é armazenada como texto na proposta;
renomear ou inativar uma condição não modifica documentos anteriores.

### Projetos

A rotina `/projetos/` mantém projetos separados das negociações, com nome,
descrição, datas, responsável, situação e vários clientes envolvidos, cada qual
com um papel. A negociação possui um projeto opcional. Propostas e tarefas
podem ser diretamente de um projeto quando não possuem negociação, ou herdar
o projeto da negociação. Ao vincular uma proposta avulsa a uma negociação,
um projeto diferente é rejeitado e a associação direta é eliminada quando
compatível. Assim, mudar o projeto da negociação move a exibição dos registros
ligados, sem duplicar registros ou totais. O painel mostra os envolvidos,
negociações, propostas e tarefas, com atalhos para criar registros no contexto.
Consultas e formulários restringem todas as associações à empresa selecionada.

### Abas da negociação e concorrentes

Os detalhes da negociação mantêm o cliente no topo e apresentam abas Tarefas,
Propostas e Concorrentes, com contagens de registros ativos vinculados. A aba
padrão é Tarefas; `?tab=proposals` e `?tab=competitors` abrem as demais.
Concorrentes são selecionados do cadastro da mesma empresa e vinculados uma
única vez por negociação, com observações próprias. A remoção inativa somente
o vínculo. Concorrentes inativados no catálogo continuam visíveis nas
negociações em que já estavam vinculados. As alterações usam POST com CSRF,
controle de empresa e transação serializada pela negociação.

### Abas de projetos e da visão 360º

Projetos agrupam os registros em Envolvidos, Negociações, Propostas e Tarefas.
A visão 360º apresenta Negociações, Propostas, Tarefas, Contatos e Histórico;
na visão por grupo há ainda a aba Empresas. Os dados e indicadores ficam no
topo, e cada aba apresenta sua quantidade. Os atalhos dos indicadores abrem
a aba correspondente. A navegação usa botões acessíveis por teclado e hashes
na URL, preservando links como `#client-proposals` e `#group-members`.
O histórico mantém o total no contador e mostra os 100 registros mais recentes.

### Etapas e atividades dos projetos

A empresa principal e o responsável aparecem no topo do projeto. A empresa
principal também participa dos envolvidos. As etapas são cadastradas e ordenadas
em Configurações > Projetos > Etapas dos projetos; desativar uma etapa preserva
as atividades já vinculadas. O quadro reutiliza as tarefas existentes, com etapa,
início previsto, prazo (data/horário da tarefa), responsável e prioridade.
A timeline mostra tempo decorrido: azul para início futuro, verde dentro do
prazo, amarelo até três dias do vencimento, vermelho vencido e cinza para
encerradas ou sem período. Não representa percentual executado. O texto anterior
do projeto é preservado como Observações e pode ser editado na respectiva aba.

No quadro, responsável, prioridade, início previsto e prazo podem ser alterados
na própria linha. O botão Salvar aplica os quatro campos juntos, valida o período
e atualiza a timeline e a aba Tarefas sem navegar. O endpoint aceita somente POST,
valida empresa/projeto e responsáveis permitidos e preserva os demais dados da tarefa.

Os detalhes do projeto têm controles globais Expandir tudo/Recolher tudo no topo,
com os ícones fornecidos pela empresa. Setas nos títulos recolhem individualmente
os blocos e cada etapa. O conteúdo permanece no navegador, preservando edições
pendentes; links para abas reabrem o bloco de acompanhamento quando necessário.

O mesmo controle global e as setas individuais estão disponíveis na negociação
e nas visões 360 por cliente e por grupo. Cada indicador e cada painel de aba
pode ser recolhido; os atalhos dos indicadores reabrem o conteúdo de destino.
