# CLAUDE.md

Template Django full-stack (Django 5.2 + DRF + Alpine.js + Tailwind CSS 4 + django-cotton).
Este arquivo define o padrão obrigatório do projeto. Siga-o em **toda** página, componente e endpoint novo.

## Stack

- **Backend**: Django 5.2, Django REST Framework, Celery + Redis, PostgreSQL (SQLite em dev), django-unfold (admin)
- **Frontend**: Alpine.js 3 (CDN), Tailwind CSS 4 via (django-tailwind-cli), django-cotton (componentes)
- **Extras**: PWA (service worker + manifest), Webpush (VAPID), Asaas (pagamentos), Sentry

## Comandos

```bash
source venv/bin/activate
python manage.py tailwind runserver
python manage.py makemigrations
python manage.py migrate
```

## Estrutura

```
core/                # settings, urls, celery, context_processors
apps/<app>/
    views.py         # Views do Django: renderizam template (HTML)
    api.py           # APIViews do DRF: entregam/recebem dados (JSON)
    serializers.py   # Serializers do DRF
    urls.py          # rotas de template + rotas de API no mesmo arquivo
    models.py
    admin.py
    tasks.py
templates/
    layouts/         # base.html, standard.html, centralized.html
    components/      # componentes cotton (COTTON_DIR = "components")
    pages/<app>/     # páginas
```

---

# Regra 1 — Toda página nova: View renderiza, APIView entrega os dados, Alpine busca, skeleton mostra o carregamento

Nunca passe dados de domínio pelo contexto do template. A `View` só devolve o HTML;
os dados vêm de uma `APIView` consumida por `fetch` no Alpine, com skeleton durante o carregamento.

### 1. View (`apps/<app>/views.py`) — só renderiza

```python
from django.views import View
from django.shortcuts import render
from django.contrib.auth.mixins import LoginRequiredMixin


class Dashboard(LoginRequiredMixin, View):

    def get(self, request):
        return render(request, "pages/dashboard/index.html")
```

Exceção: dados estáticos que existem antes da renderização (ex.: lista de planos em
`apps/billing/views.py`) podem ir no contexto. Qualquer coisa do usuário logado, lista,
detalhe ou algo que mude → API.

### 2. APIView (`apps/<app>/api.py`) — só dados

```python
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated


class DashboardData(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({
            "items": ItemSerializer(queryset, many=True).data,
        }, status=status.HTTP_200_OK)
```

### 3. URLs (`apps/<app>/urls.py`) — template primeiro, API depois sob `api/`

```python
from django.urls import path
from apps.dashboard import views, api


urlpatterns = [
    path("painel", views.Dashboard.as_view(), name="dashboard_template"),

    path("api/dashboard", api.DashboardData.as_view(), name="dashboard_data"),
]
```

- Caminhos de página em **português** (`assinatura`, `redefinir-senha`, `perfil`).
- Caminhos de API em **inglês**, sempre prefixados com `api/`.
- Quando o nome colide, a rota de template leva o sufixo `_template`
  (`subscription_create_template` × `subscription_create`).
- Registre o app em `core/urls.py` com `path("", include("apps.<app>.urls"))`.

### 4. Template (`templates/pages/<app>/index.html`)

Estende `layouts/standard.html` (com navbar) ou `layouts/centralized.html` (conteúdo centralizado, sem navbar).
Os layouts já trazem `x-data="alpine"` no `<body>` — o `Alpine.data("alpine", ...)` da página preenche isso.
Blocos disponíveis: `"head"`, `"body"`, `"components"` (modais), `"script"`.

```html
{% extends "layouts/standard.html" %}


{% block "body" %}
<div class="bg-white/5 backdrop-blur-xl backdrop-saturate-150 border border-white/15 rounded-2xl">
    <div class="p-4 text-center">
        <p class="font-teko font-semibold text-white text-2xl tracking-wide">Painel</p>
        <p class="text-gray-300 text-sm">Acompanhe seus dados</p>
    </div>

    <!-- SKELETON: visível por padrão (sem x-cloak), some quando os dados chegam -->
    <div class="space-y-8 p-4" x-show="loading">
        <template x-for="i in 4">
            <div class="flex justify-between items-center gap-2 animate-pulse">
                <div class="bg-white/10 rounded-lg w-32 h-4"></div>
                <div class="bg-white/10 rounded-lg w-16 h-4"></div>
            </div>
        </template>
    </div>

    <!-- CONTEÚDO: x-cloak para não piscar antes do Alpine iniciar -->
    <div class="space-y-8 p-4" x-show="!loading" x-cloak>
        <template x-for="item in items" :key="item.id">
            <div class="flex justify-between items-center gap-2 text-sm">
                <p class="font-medium text-white" x-text="item.name"></p>
                <p class="text-gray-300" x-text="item.value || '-'"></p>
            </div>
        </template>
    </div>
</div>
{% endblock %}


{% block "script" %}
<script>
document.addEventListener("alpine:init", () => {
    Alpine.data("alpine", () => ({

        loading: true,
        items: [],

        init() {
            this.getData()
        },

        getData() {
            fetch("{% url 'dashboard_data' %}")
            .then(response => response.json())
            .then(data => {
                this.items = data.items
            })
            .finally(() => {
                this.loading = false
            })
        },

    }))
})
</script>
{% endblock %}
```

### Regras do skeleton

- `loading: true` no estado inicial e `this.loading = false` no `.finally()` do fetch.
- O bloco de skeleton usa `x-show="loading"` e **não** leva `x-cloak` (precisa aparecer antes do Alpine carregar).
- O bloco de conteúdo usa `x-show="!loading"` **com** `x-cloak`.
- O skeleton imita a forma real do conteúdo: mesmas alturas, mesmo espaçamento, mesmo arredondamento.
- Barras de skeleton: `bg-white/10 rounded-lg` + `animate-pulse` no container.
- Card/bloco inteiro carregando → o skeleton repete a mesma estrutura do card.

### Regras do Alpine

- Um único `Alpine.data("alpine", ...)` por página, dentro de `document.addEventListener("alpine:init", ...)`.
- URLs sempre via `{% url '...' %}`, nunca hardcoded.
- Escrita (POST/PUT/DELETE) usa `loading` separado como guarda de duplo clique e envia
  `"X-CSRFToken": "{{ csrf_token }}"` + `"Content-Type": "application/json"`.
- Erro/sucesso vão para o toast global: `this.$dispatch("show-message", { message: ..., messageType: "success" | "error" })`.
- Erros de campo do serializer são guardados num objeto de erros e passados ao `c-html.input` via `errors="..."`.

Padrão de escrita:

```javascript
itemUpdate() {
    if (this.loading) return
    this.loading = true

    fetch("{% url 'item_update' %}", {
        method: "PUT",
        headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": "{{ csrf_token }}",
        },
        body: JSON.stringify({ ...this.item }),
    })
    .then(async response => {
        const data = await response.json()
        if (!response.ok) throw data
        return data
    })
    .then(data => {
        this.$dispatch("show-message", { message: "Dados atualizados", messageType: "success" })
    })
    .catch(data => {
        this.errors = data
    })
    .finally(() => {
        this.loading = false
    })
},
```

Exceção à Regra 1: fluxos de autenticação (login, redefinição de senha, exclusão de conta)
continuam com `View` + `Form` + POST tradicional, como já está em `apps/account/`.

---

# Regra 2 — Escala de espaçamento e tamanho do Tailwind

Classes de espaçamento e tamanho usam **apenas** potências de 2: `1, 2, 4, 8, 16, 32, 64`.

Vale para: `p-`, `px-`, `py-`, `pt-`, `pb-`, `pl-`, `pr-`, `m-`, `mx-`, `my-`, `mt-`, `mb-`,
`gap-`, `gap-x-`, `gap-y-`, `space-x-`, `space-y-`, `size-`, `w-`, `h-`, `min-w-`, `min-h-`,
`top-`, `right-`, `bottom-`, `left-`, `inset-`, `translate-`.

```html
<!-- certo -->
<div class="space-y-8 gap-x-4 p-4 rounded-2xl size-16">
<div class="px-4 py-2">

<!-- errado -->
<div class="space-y-6 gap-x-3 p-5 size-12">
<div class="px-3 py-1.5 mt-10">
```

Não se aplica a: `max-w-*` / `w-full` semânticos (`max-w-lg`, `max-w-xl`, `w-full`, `min-h-svh`),
escalas de tipografia (`text-sm`, `text-2xl`), `border`, `blur-*`, opacidades e fracionários
(`w-1/2`, `inset-0`). Valores arbitrários (`blur-[128px]`, `-top-28`) são exceção — use só quando
não houver alternativa na escala.

Exceção para ícones: `size-5` e `size-6` são permitidos na prop `size` dos componentes `c-icon`
(tamanhos nativos do Heroicons).

---

# Regra 3 — Arredondamento

| Tamanho do elemento | Classe | Onde usar |
|---|---|---|
| Pequeno | `rounded-lg` | botões, inputs, selects, textareas, badges, barras de skeleton, toasts |
| Médio | `rounded-2xl` | cards, painéis, containers de conteúdo, blocos de seção |
| Grande | `rounded-4xl` | modais centrais, drawers `top`/`bottom` (`rounded-t-4xl` / `rounded-b-4xl`), seções de destaque |

`rounded-full` é exceção legítima para avatares, indicadores circulares e blobs decorativos.
Nunca use `rounded`, `rounded-md`, `rounded-xl` ou `rounded-3xl`.

---

# Componentes (django-cotton)

Sempre reutilize os componentes existentes em `templates/components/` antes de escrever HTML cru.

| Componente | Uso |
|---|---|
| `<c-html.button variant="confirm\|cancel\|link" type="button">` | botões |
| `<c-html.a variant="..." href="...">` | links com aparência de botão |
| `<c-html.input label="" name="" errors="" x-model="">` | campo de texto |
| `<c-html.input.textarea>`, `<c-html.input.date>`, `<c-html.input.switch>` | variantes de campo |
| `<c-html.input.select>`, `<c-html.input.select.multiple>` | selects |
| `<c-modal title="" variable="nomeDaVar" position="left\|right\|top\|bottom\|">` | modais e drawers (dentro do bloco `"components"`) |
| `<c-message>` | toast global (já incluso nos layouts) |
| `<c-navbar>` | topo (já incluso no `standard.html`) |
| `<c-icon.outline.<nome>>` / `<c-icon.solid.<16\|20\|24>.<nome>>` | ícones Heroicons |
| `<c-icon.brand.<nome>>` | logos de marcas (`apple`, `google_play`) |

Ícones: nomes sempre com `_` (`calendar_days`, nunca `calendar-days`). Para mudar o tamanho use a prop
`size` (`<c-icon.outline.bell size="size-8">`), nunca `size-*` dentro de `class`. Não escreva `<svg>` direto nas páginas.

Escolha a pasta do ícone pelo tamanho final na tela, pois cada uma tem um desenho próprio para aquele tamanho
(para 16px use `solid.16`, nunca `solid.20` com `size="size-4"`):

| Pasta | Quando usar |
|---|---|
| `outline` | padrão para navegação, títulos e ícones de destaque (24px ou mais) |
| `solid.20` | dentro de botões, inputs, selects e toasts |
| `solid.16` | espaços apertados: badges, textos `text-xs`, tabelas densas |
| `solid.24` | ícone cheio em tamanho grande (ex.: estado ativo de um item do menu) |

Componente novo vai em `templates/components/`, declara suas props com `<c-vars class ... />`,
aceita `class` como primeira classe do elemento raiz e repassa `{{ attrs }}`.

---

# Convenções gerais

- Todo texto visível ao usuário em **português do Brasil**; código, nomes de variáveis, campos de API e nomes de rota em inglês.
- Views e APIViews são **class-based**, uma classe por rota, sem `@api_view`.
- Nome de classe reflete a ação: `Dashboard`, `SubscriptionCreate`, `ProfileUpdate`.
- Proteja páginas com `LoginRequiredMixin` e APIs com `permission_classes = [IsAuthenticated]`.
- Otimize queries: `select_related` / `prefetch_related` / `only` (já é o padrão do template).
- Tema escuro fixo: fundo `bg-[#101010]`, superfícies `bg-white/5` + `backdrop-blur-xl backdrop-saturate-150` + `border border-white/15`, texto `text-white`, secundário `text-gray-300`, ação `blue-600`, destrutivo `red-600`.
- Títulos usam `font-teko font-semibold tracking-wide`; corpo usa Poppins (padrão do `body`).
- Transições: `duration-300` para hover, `duration-500` para modais/toasts.
- Tarefas assíncronas (email, webpush, integrações) vão para `tasks.py` do app via Celery.
- Nunca commitar `.env`, `db.sqlite3` ou `.DS_Store`.
