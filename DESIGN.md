# DESIGN.md — Sistema de Diseño Corporativo de VIABLE Consultores

> **Documento maestro de identidad visual, tokens CSS, tipografía, componentes UI y estándares de accesibilidad** extraído de [`dashboard_viable`](README.md) para garantizar consistencia visual y técnica en futuros proyectos de **VIABLE Consultores**.

---

## 1. Identidad de Marca y Filosofía Visual

### Personalidad y Tono Visual
- **Carácter de la firma:** Consultoría jurídica, regulatoria y energética moderna. El diseño proyecta **autoridad ejecutiva, claridad operativa y calidez controlada**.
- **Lenguaje visual ("Editorial + Operativo"):**
  - **Editorial en jerarquía principal:** Los títulos de página, login y encabezados de modales usan tipografía serif (`Newsreader`) para evocar rigor jurídico e institucionalidad.
  - **Limpio y tabular en operación:** Los tableros, filtros, formularios y tablas usan tipografía sans-serif moderna (`Geist` / `Plus Jakarta Sans`) y monoespaciada (`Geist Mono`) para códigos, horas y cifras financieras en `COP`.
  - **Superficies de aire y contraste:** Fondo general azul hielo muy tenue (`#F4F8FB`), tarjetas blancas puras (`#FFFFFF`) delimitadas por bordes fríos sutiles (`#D8E2EA`) y anclas de navegación en azul marino profundo (`#00293F`) con energía focal en naranja (`#FF7D05`).

### Logotipo Oficial (`ViableLogo`)
Implementado en [`components/brand/ViableLogo.tsx`](components/brand/ViableLogo.tsx). Consta de un isotipo cuadrado redondeado (`40x40`, `rx="10"`) con una `V` blanca y un punto/arco dinámico en naranja (`#FF7D05`), acompañado del wordmark en minúsculas **`viable`** (`font-bold tracking-tight`) y el descriptor en mayúsculas **`CONSULTORES`** (`font-semibold uppercase tracking-[0.22em]`).

| Variante (`variant`) | Uso recomendado | Fondo del isotipo | Color wordmark | Color subtítulo |
| :--- | :--- | :--- | :--- | :--- |
| `dark` | Barra lateral, drawer móvil y panel visual de login (`#00293F`) | `#0A3B57` | `#FFFFFF` (`text-white`) | `text-slate-300` |
| `light` | Fondos blancos o `#F4F8FB` (login móvil, reportes imprimibles) | `#00293F` | `#00293F` | `text-slate-600` |

| Tamaño (`size`) | Icono SVG | Wordmark (`viable`) | Subtítulo (`CONSULTORES`) | Uso típico |
| :--- | :--- | :--- | :--- | :--- |
| `sm` | `h-7 w-7` (`28px`) | `text-lg` | `text-[8px]` | Drawer móvil, encabezados compactos |
| `md` | `h-8 w-8` (`32px`) | `text-xl` | `text-[9px]` | Sidebar desktop, card de login móvil |
| `lg` | `h-10 w-10` (`40px`) | `text-2xl` | `text-[10px]` | Panel hero de login desktop |

```svg
<!-- Isotipo oficial VIABLE Consultores (40x40) -->
<svg aria-hidden="true" viewBox="0 0 40 40" width="40" height="40" fill="none">
  <!-- Sobre fondo oscuro usar #0A3B57; sobre fondo claro usar #00293F -->
  <rect width="40" height="40" rx="10" fill="#00293F" />
  <path d="M11 13.5L18.6 28.5H21.4L29 13.5H24.6L20 23.1L15.4 13.5H11Z" fill="#FFFFFF" />
  <circle cx="20" cy="11" r="3.4" fill="#FF7D05" />
  <path d="M25.5 9.2C27.4 10.1 28.8 11.7 29.4 13.7" stroke="#FF7D05" stroke-width="2" stroke-linecap="round" />
</svg>
```

### Motivos Decorativos de Marca
- **Emblema geométrico eólico (Login):** En [`app/(auth)/login/page.tsx`](app/%28auth%29/login/page.tsx), el panel izquierdo `#00293F` incluye un SVG sutil al `10%` de opacidad (`opacity-10`) inspirado en aspas eólicas (`#E3F0F8` y `#FF7D05`) con un gradiente inferior `from-[#001B2B]/70 to-transparent` y un halo radial difuso (`bg-[#0A4668]/50 blur-3xl`).
- **Luz ambiental en Hero Banners:** Los encabezados principales oscuros utilizan un halo sutil en la esquina superior derecha (`bg-[#FF7D05]/20 blur-2xl pointer-events-none`) sin interferir con la legibilidad del texto.

---

## 2. Sistema de Color y Tokens CSS

### Paleta Corporativa Principal
| Nombre | HEX | Variable CSS (`globals.css`) | Rol en la interfaz |
| :--- | :--- | :--- | :--- |
| **Viable Navy** | `#00293F` | `--viable-navy` | Color primario de marca, texto principal, sidebar, cabeceras de tabla/modal y botones secundarios |
| **Navy Deep** | `#001B2B` | `--viable-navy-deep` | Footer del sidebar (`#001B2B/60`), gradientes oscuros y backdrop de modales |
| **Navy Hover** | `#003A59` | `--viable-navy-hover` | Estado `:hover` sobre botones o superficies `#00293F` |
| **Navy Accent** | `#0F4C6E` | — | Estado intermedio, badges de Perfil Administrativo y series secundarias en gráficos |
| **Logo Dark Base** | `#0A3B57` | — | Fondo del isotipo cuando va sobre `#00293F` |
| **Viable Orange** | `#FF7D05` | `--viable-orange` | Color de acento energético, CTAs primarios, indicador activo de menú y anillo de foco `:focus-visible` |
| **Orange Hover** | `#E86F00` | — | Estado `:hover` en botones primarios `#FF7D05` |
| **Orange Text (AA)** | `#B85000` | `--viable-orange-text` | Texto naranja accesible sobre blanco (`#FFFFFF`) o `#F9FCFE` (kickers, iconos de filtro, enlaces) |
| **Orange Text Dark** | `#7A3500` | — | Texto de alto contraste sobre fondos suaves `#FFF4E8` |

### Superficies, Fondos y Bordes
| Nombre | Valor | Variable CSS / Clase | Rol en la interfaz |
| :--- | :--- | :--- | :--- |
| **App Canvas** | `#F4F8FB` | `bg-[#F4F8FB]` | Fondo global de la aplicación (`<body>` y `PlatformShell`) |
| **Card Surface** | `#FFFFFF` | `--background` / `bg-white` | Tarjetas, paneles, tablas, formularios y modales |
| **Subtle Tint** | `#F9FCFE` | `bg-[#F9FCFE]` | Encabezados de bloques internos, estados vacíos con borde punteado, `:hover` en filas de tabla |
| **Soft Sky** | `#E3F0F8` / `#EAF3F8` / `#EDF5FA` | `--viable-sky` | Badges informativos, cajas de iconos Navy, botones tonales y cabeceras móviles de tabla |
| **Soft Warm** | `#FFF4E8` / `#FFF9F2` | — | Cajas de iconos cálidos, badges `En Revisión` / `Pendiente`, alertas informativas cálidas |
| **Structural Border** | `#D8E2EA` | `--viable-border` | Bordes de tarjetas, divisores del topbar, tablas y skeletons |
| **Input Border** | `#64748B` | `--viable-input-border` | Borde `1.5px` de `.viable-input` para garantizar contraste de campo |
| **Modal Backdrop** | `rgba(0, 27, 43, 0.58)` | `dialog.viable-modal::backdrop` | Fondo atenuado de diálogos nativos (`#00111C` al `60%` máx. en drawer móvil) |

### Colores Semánticos y Semáforos
| Estado / Semántica | Texto | Fondo | Borde / Acento | Uso |
| :--- | :--- | :--- | :--- | :--- |
| **Éxito / Saludable (Verde)** | `#166534` / `text-emerald-800` | `bg-emerald-50` | `border-emerald-200` / `#059669` | Proyectos `< 80%`, `Finalizado`, `Aprobado`, `Activo` |
| **Atención / Alerta (Amarillo-Naranja)** | `#7A3500` / `text-amber-900` | `bg-[#FFF4E8]` / `bg-amber-50` | `border-[#FF7D05]/40` / `border-amber-300` | Consumo `80%–100%`, vencimiento `<= 5d`, `En Revisión`, `Pendiente`, `Suspendido` |
| **Crítico / Error (Rojo)** | `#B42318` | `bg-[#FEF3F2]` | `border-red-300` | Sobrecosto `> 100%`, vencido, `Atrasado`, `Observado`, `Rechazada`, errores de formulario |
| **Neutro / Inactivo** | `text-slate-700` / `#334155` | `bg-slate-100` | `border-slate-300` / `#64748B` | `Por Iniciar`, `Inactivo`, `Borrador`, `Baja`, `Sin Respuesta` (`#94A3B8` en gráficos) |
| **Auxiliares de Categoría** | `text-indigo-800`, `text-teal-800`, `text-sky-900` | `bg-indigo-50`, `bg-teal-50`, `bg-sky-50` | `border-indigo-200`, `border-teal-200`, `border-sky-200` | Tipos de asignación de horas, etapas tempranas, etiquetas de módulo |

> [!IMPORTANT]
> **Regla Obligatoria de Contraste WCAG AA con el Naranja Corporativo:**
> 1. **Sobre fondo `#FF7D05`**, el texto e iconos deben ir **siempre en `#00293F` (azul marino en negrita)**; nunca en blanco (`#FFFFFF`), ya que blanco sobre `#FF7D05` no cumple el ratio mínimo 4.5:1.
> 2. **Texto naranja sobre fondo claro (`#FFFFFF` o `#F9FCFE`)** debe usar **`#B85000`** (`--viable-orange-text`), o **`#7A3500`** cuando esté sobre tintes cálidos `#FFF4E8`. Reserva `#FF7D05` puro para fondos de botón, bordes izquierdos, puntos indicadores, trazos de gráfico y anillos de foco.

### Bloque CSS Base (`app/globals.css`)
El sistema utiliza **Tailwind CSS v4** (`@import "tailwindcss";`) y **Light-first corporate mode** (aunque declara variables `.dark` de compatibilidad `shadcn/ui`, la plataforma corporativa opera en modo claro institucional sobre `#F4F8FB` y `#FFFFFF`).

```css
@import "tailwindcss";
@import "tw-animate-css";
@import "shadcn/tailwind.css";

@custom-variant dark (&:is(.dark *));

:root {
  --viable-navy: #00293f;
  --viable-navy-deep: #001b2b;
  --viable-navy-hover: #003a59;
  --viable-orange: #ff7d05;
  --viable-orange-text: #b85000;
  --viable-sky: #e3f0f8;
  --viable-border: #d8e2ea;
  --viable-input-border: #64748b;
  --background: oklch(1 0 0);
  --foreground: oklch(0.145 0 0);
  --card: oklch(1 0 0);
  --card-foreground: oklch(0.145 0 0);
  --popover: oklch(1 0 0);
  --popover-foreground: oklch(0.145 0 0);
  --primary: oklch(0.205 0 0);
  --primary-foreground: oklch(0.985 0 0);
  --secondary: oklch(0.97 0 0);
  --secondary-foreground: oklch(0.205 0 0);
  --muted: oklch(0.97 0 0);
  --muted-foreground: oklch(0.556 0 0);
  --accent: oklch(0.97 0 0);
  --accent-foreground: oklch(0.205 0 0);
  --destructive: oklch(0.577 0.245 27.325);
  --border: oklch(0.922 0 0);
  --input: oklch(0.922 0 0);
  --ring: oklch(0.708 0 0);
  --radius: 0.625rem;
}

@theme inline {
  --color-background: var(--background);
  --color-foreground: var(--foreground);
  --color-viable-navy: var(--viable-navy);
  --color-viable-orange: var(--viable-orange);
  --font-sans: var(--font-sans);
  --font-serif: var(--font-newsreader), Georgia, serif;
  --font-mono: var(--font-geist-mono), ui-monospace, monospace;
  --font-heading: var(--font-sans);
  --radius-sm: calc(var(--radius) * 0.6);
  --radius-md: calc(var(--radius) * 0.8);
  --radius-lg: var(--radius);
  --radius-xl: calc(var(--radius) * 1.4);
  --radius-2xl: calc(var(--radius) * 1.8);
}
```

---

## 3. Tipografía y Jerarquía Editorial

### Familias Tipográficas (`next/font/google` en `app/layout.tsx`)
Las fuentes se cargan con `subsets: ['latin']` y `display: 'swap'`:
- **`Geist`** (`--font-sans`): Tipografía principal de interfaz (`font-sans`).
- **`Plus_Jakarta_Sans`** (`--font-plus-jakarta`): Cargada en `<html>` como respaldo corporativo geométrico/humanista.
- **`Newsreader`** (`--font-newsreader`, `font-serif`): Tipografía editorial para títulos principales (`h1`), encabezados de login y títulos de modales.
- **`Geist_Mono`** (`--font-geist-mono`, `font-mono`): Códigos de proyecto/actividad/cliente (`PRJ-2026-01`), NIT, fechas cortas, horas (`12.5 h`), porcentajes (`85%`) y montos en `COP`.

### Escala Tipográfica
| Nivel | Clase / Regla | Tamaño y Altura | Peso | Color habitual |
| :--- | :--- | :--- | :--- | :--- |
| **Título de Página** | `.viable-page-title font-serif` | `clamp(1.5rem, 1.15rem + 1.1vw, 2.125rem)` · `leading-[1.2]` | `font-semibold` (`600`) | `#FFFFFF` (en hero) o `#00293F` |
| **Título Login** | `font-serif text-3xl tracking-tight` | `1.875rem` (`30px`) | `font-semibold` (`600`) | `#00293F` |
| **Título de Modal** | `font-serif text-xl` | `1.25rem` (`20px`) | `font-semibold` (`600`) | `#FFFFFF` (cabecera `#00293F`) |
| **Kicker / Eyebrow** | `text-xs` o `text-[11px] uppercase tracking-wider` / `tracking-[0.16em]` | `11px`–`12px` | `font-semibold` (`600`) | `#B85000` (sobre claro) / `#FF7D05` (sobre `#00293F`) |
| **Título de Tarjeta / Panel** | `text-base` | `1rem` (`16px`) | `font-bold` (`700`) | `#00293F` |
| **Métrica KPI** | `text-3xl tracking-tight` (`text-2xl font-mono` en cifras `COP`) | `1.5rem`–`1.875rem` | `font-bold` (`700`) | `#00293F` (o `#B42318` si vencido) |
| **Cuerpo estándar** | `text-sm` (`14px`) | `14px` | `font-normal` / `font-medium` | `#00293F` / `text-slate-600` |
| **Inputs (anti-zoom iOS)** | `.viable-input` (`font-size: max(1rem, 1em)`) | `>= 16px` | Heredado | `#00293F` |
| **Metadatos y Badges** | `text-xs` / `text-[11px]` | `11px`–`12px` | `font-semibold` / `font-medium` | Según mapa semántico |

---

## 4. Layout, Retículas, Radii y Elevación

### Shell de Plataforma (`PlatformShell` + `SidebarNav` + `MobileNavDrawer`)
Definido en [`components/layout/PlatformShell.tsx`](components/layout/PlatformShell.tsx), [`SidebarNav.tsx`](components/layout/SidebarNav.tsx) y [`MobileNavDrawer.tsx`](components/layout/MobileNavDrawer.tsx):
- **Sidebar Desktop (`lg+`):** Fija a la izquierda (`lg:w-72` = `288px`, `lg:fixed lg:inset-y-0 lg:left-0 z-30 shadow-xl`), fondo `#00293F`.
  - Cabecera superior con `<ViableLogo variant="dark" size="md" />` y divisor `border-b border-white/10`.
  - Sección `Módulos operativos` (`text-[11px] uppercase tracking-[0.16em] text-slate-300/80`).
  - Item activo (`[aria-current="page"]`): `background-color: rgba(255, 255, 255, 0.11)`, `border-left: 4px solid #FF7D05`, icono en `#FF7D05`, texto `font-semibold text-white`.
  - Footer de usuario (`bg-[#001B2B]/60 border-t border-white/10`): avatar circular `h-10 w-10` con iniciales (`bg-[#FF7D05] text-[#00293F] font-bold`), nombre, cargo, pills de perfil y nivel jerárquico, y botón `Cerrar sesión`.
- **Drawer Móvil (`< lg`):** Usa `<dialog className="viable-drawer">` nativo con `scroll-snap-type: x mandatory`, ancho `--drawer-width: min(20rem, 84dvw, 100dvw - 24px)`, soporte de swipe para cerrar y backdrop animado por `scroll-timeline` cuando el navegador lo soporta.
- **Topbar Sticky:** `sticky top-0 z-20 border-b border-[#D8E2EA] bg-white/95 backdrop-blur-sm` con botón menú en móvil, identidad del cargo actual y hasta 3 accesos rápidos en formato pill según perfil RBAC.
- **Área de Contenido (`.workspace-container`):** `container-type: inline-size`, padding `px-4 py-6 sm:px-6 lg:px-8`, contenedor centrado `mx-auto max-w-7xl` y ritmo vertical entre secciones de `space-y-6` (`24px`).

### Layout Split de Autenticación (`/login`)
- Grilla `grid-cols-1 lg:grid-cols-12 min-h-dvh bg-[#F4F8FB]`.
- **Prioridad móvil (`order-1 lg:order-2`):** El formulario aparece primero arriba en dispositivos móviles para que el teclado virtual no oculte el botón de envío. En desktop ocupa `lg:col-span-6` con tarjeta `rounded-2xl bg-white p-6 sm:p-8 lg:border lg:border-[#D8E2EA] lg:shadow-[0_20px_50px_-24px_rgba(0,41,63,0.18)]`.
- **Panel visual (`hidden lg:flex lg:order-1 lg:col-span-6`):** Fondo `#00293F`, emblema geométrico y `<ViableLogo variant="dark" size="lg" />`.

### Retículas Adaptables con Container Queries (`@container`)
El contenedor principal `.workspace-container` define `container-type: inline-size`, permitiendo que las grillas respondan al ancho real del área útil (descontando la barra lateral):

```css
.scorecard-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 1rem;
}

@container (min-width: 36rem) {
  .scorecard-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@container (min-width: 64rem) {
  .scorecard-grid {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
}
```

- **Grillas de dashboard:** `grid-cols-1 xl:grid-cols-12 gap-6` (8 columnas para tabla de salud + 4 para entregas próximas) y `grid-cols-1 xl:grid-cols-2 gap-6` para gráficos comparativos.

### Escala de Radios y Elevación
| Elemento | Radio (`border-radius`) | Sombra (`box-shadow`) |
| :--- | :--- | :--- |
| Tarjetas, paneles, héroes y modales | `rounded-2xl` (`16px`) | `shadow-xs` (tarjetas), `shadow-sm` (héroe), `shadow-2xl` (modales) |
| Inputs, cajas de iconos (`h-9`/`h-10`), tarjetas Kanban y bloques vacíos | `rounded-xl` (`12px`) | Sin sombra o `hover:shadow-sm`; `shadow-xl` en drag overlay |
| Botones principales/secundarios, badges, avatares y controles segmentados | `rounded-full` | `shadow-xs` / `shadow-sm` en CTAs primarios |
| Barra lateral desktop (`<aside>`) | Recta en borde izquierdo | `shadow-xl` |

---

## 5. Catálogo de Componentes y Patrones UI

### Jerarquía de Botones
| Nivel | Apariencia (clases Tailwind) | Cuándo usarlo |
| :--- | :--- | :--- |
| **Primario Energía** | `rounded-full bg-[#FF7D05] text-[#00293F] font-bold hover:bg-[#e86f00] min-h-11 px-5 py-2` (`min-h-12` en login) | Acción principal de la vista (`Iniciar sesión`, `+ Nuevo Cliente`, `Registrar horas`, `Guardar cambios`) |
| **Secundario Ejecutivo** | `rounded-full bg-[#00293F] text-white font-semibold hover:bg-[#003A59] px-3.5 py-2` | Accesos administrativos o de gestión relevantes (`Admin`, `Gestionar`) |
| **Tonal Sky** | `rounded-full border border-[#00293F]/20 bg-[#EDF5FA] text-[#00293F] font-semibold hover:bg-[#DFEEF7]` | Acciones de navegación o soporte en topbar y tarjetas |
| **Outline / Cancelar** | `rounded-full border border-slate-300 bg-white text-slate-700 font-semibold hover:bg-slate-50 min-h-11 px-5 py-2` | Cancelar modales, acciones secundarias neutras |
| **Control Segmentado (Tabs/Toggle)** | Contenedor `rounded-full border border-[#D8E2EA] bg-[#F9FCFE] p-0.5`; opción activa `bg-[#00293F] text-white`, inactiva `text-[#00293F] hover:bg-[#EDF5FA]` | Cambio entre vistas (`Por mes` / `Por abogado`, filtros de estado) |

### Hero Banner de Módulo
Usado en [`app/(platform)/dashboard/page.tsx`](app/%28platform%29/dashboard/page.tsx):
- Contenedor: `relative overflow-hidden rounded-2xl bg-[#00293F] text-white p-6 sm:p-8 shadow-sm`.
- Halo decorativo superior derecho: `bg-[#FF7D05]/20 blur-2xl`.
- Parte superior: pills de contexto (ej. badge de perfil + `Nivel X · Cargo`), título `viable-page-title font-serif font-semibold text-white` (`id="main-content"` para el skip-link) y subtítulo `text-slate-200` con `max-w-2xl`.
- En módulos operativos internos (como `ClientsWorkspace`), también se usa una cabecera limpia sobre fondo `#F4F8FB`: kicker `text-xs font-semibold uppercase tracking-wider text-[#B85000]`, título `viable-page-title font-serif font-semibold text-[#00293F]` y CTA pill `#FF7D05` alineado a la derecha.

### Scorecards KPI (`DashboardKpiCards`)
- Tarjeta `rounded-2xl border border-[#D8E2EA] bg-white p-5 shadow-xs flex flex-col justify-between`.
- Encabezado con etiqueta `text-xs font-semibold uppercase tracking-wider text-slate-600` e icono en caja `h-9 w-9 rounded-xl` (`bg-[#EAF3F8] text-[#00293F]` o `bg-[#FFF4E8] text-[#B85000]`).
- Métrica central en `text-3xl font-bold tracking-tight` (`font-mono` para horas y moneda).
- Pie separado por `mt-3 pt-3 border-t border-slate-100` con barra de progreso (`h-1.5 rounded-full bg-slate-100`), píldoras de conteo o aviso de reserva RBAC (`Lock`).

### Formularios y Validación Diferida (`.viable-input`)
Implementados en [`app/globals.css`](app/globals.css) y [`components/auth/LoginForm.tsx`](components/auth/LoginForm.tsx):
- **Campos confortables:** `.viable-input` tiene `min-height: 48px` (`52px` en `@media (pointer: coarse)`), `border: 1.5px solid #64748b`, `border-radius: 0.75rem`, `font-size: max(1rem, 1em)`.
- **Etiquetas e instrucciones (Anti-Autofill):** El `<label>` (`text-sm font-semibold text-[#00293F]` o `text-xs uppercase tracking-wider`) y la nota de ayuda (`text-xs text-slate-600`) se ubican **encima** del `<input>` para evitar que el popover de autocompletado del navegador tape las instrucciones.
- **Validación diferida (`:user-invalid`):** Los errores (`.viable-field-error` en `#B42318`) solo se revelan después de que el usuario interactúa con el campo usando `:is(.viable-input):is(:user-invalid, .user-invalid-fallback)` combinado con `.viable-field:has(...)` y un fallback JS para navegadores sin `:user-invalid`. El estado válido marca borde `#166534`.

### Modales Nativos (`<dialog className="viable-modal">`) y Sheets Laterales
- **Modales de creación/edición (`UserFormDialog`, `ClientFormDialog`, `ProjectFormDialog`, `TimeEntryFormDialog`):**
  - Elemento nativo `<dialog className="viable-modal rounded-2xl shadow-2xl">` (`width: min(46rem, calc(100dvw - 2rem))`, `max-height: min(90dvh, 56rem)`).
  - Cabecera fija `bg-[#00293F] px-6 py-4 text-white` con kicker `text-[11px] uppercase tracking-[0.16em] text-[#FF7D05]`, título `font-serif text-xl font-semibold` y botón cerrar `h-10 w-10 rounded-xl bg-white/10`.
  - Cuerpo desplazable `px-6 py-5 space-y-5` y pie con `border-t border-slate-200` (`Cancelar` outline + CTA `#FF7D05` con icono `<Save />` o `<Loader2 className="animate-spin" />`).
- **Paneles laterales (`Sheet` de `@base-ui/react`):** Usados en `TaskDetailSheet` y `ProposalFollowUpSheet` para inspeccionar bitácoras, subtareas y comentarios sin perder el contexto del tablero.

### Tablas Responsivas (`.table-wrapper` + `.viable-responsive-table`)
- **Desktop (`>= 40rem` de contenedor):** Cabecera `thead` pegajosa (`sticky top-0 z-2 bg-[#00293F] text-white text-[11px] uppercase tracking-wider`), primera columna `tbody th` pegajosa a la izquierda (`font-mono text-xs font-bold text-[#00293F] bg-white border-r border-slate-100`) y filas con `hover:bg-[#F9FCFE]`.
- **Contenedor estrecho (`< 40rem` por `@container`):** La tabla se transforma automáticamente en tarjetas apiladas (`border: 1px solid #d8e2ea; border-radius: 1rem`), ocultando el `<thead>`, convirtiendo el `<th scope="row">` en cabecera `#EDF5FA` y mostrando cada celda `<td>` con su etiqueta mediante `content: attr(data-label) ": "`.

### Matriz Completa de Badges, Estados y Semáforos

#### Perfiles RBAC (`lib/permissions.ts`)
| Perfil | Pill sólida (Hero / Sidebar) | Surface Pill (Tablas / Cards) |
| :--- | :--- | :--- |
| `Maestro` | `bg-[#FF7D05] text-[#00293F]` | `border-[#FF7D05]/40 bg-[#FFF4E8] text-[#7A3500]` |
| `administrativo` | `bg-[#0F4C6E] text-white` | `border-[#0F4C6E]/30 bg-[#EAF3F8] text-[#00293F]` |
| `Junior` | `bg-slate-200 text-[#00293F]` | `border-slate-300 bg-slate-100 text-slate-800` |

#### Semáforo Presupuestal y de Plazo (`ProjectProgressTable` / `ProjectFormDialog`)
| Nivel | Condición | Badge | Punto / Barra |
| :--- | :--- | :--- | :--- |
| **Verde (`Saludable`)** | Consumo `< 80%` y en plazo | `bg-emerald-50 text-emerald-800 border-emerald-200` | `bg-emerald-600` |
| **Amarillo (`Atención`)** | Consumo `80%–100%` o vence en `<= 5 días` | `bg-amber-50 text-amber-900 border-amber-300` | Dot `bg-amber-500` · Barra `bg-[#FF7D05]` |
| **Rojo (`Crítico`)** | Consumo `> 100%` o fecha vencida (no Finalizado) | `bg-[#FEF3F2] text-[#B42318] border-red-300` | `bg-[#B42318]` |

#### Prioridades y Estados Operativos
- **Prioridad:** `Crítica` (`bg-[#FEF3F2] text-[#B42318] border-red-300`), `Alta` (`bg-[#FFF4E8] text-[#7A3500] border-[#FF7D05]/45`), `Media` (`bg-[#EAF3F8] text-[#00293F] border-[#0F4C6E]/30`), `Baja` (`bg-slate-100 text-slate-700 border-slate-300`).
- **Actividades Kanban (`ACTIVITY_STATUS_META`):** `Por Iniciar` (slate + borde superior `slate-400`), `En Estructuración` (`#EAF3F8` + `#00293F`), `En Revisión` (`#FFF4E8` + `#FF7D05`), `Aprobado` (`emerald-50` + `emerald-600`), `Atrasado` (`#FEF3F2` + `#B42318`).
- **Aprobación de Horas:** `Pendiente` (`#FFF4E8`/`#7A3500`), `Aprobado` (`emerald-50`/`emerald-800`), `Observado` (`#FEF3F2`/`#B42318`).
- **Viable Docs:** `Borrador` (slate), `En Revisión` (`#FFF4E8`/`#7A3500`), `Aprobado` (`emerald-50`/`emerald-900`), `Emitido` (`bg-[#00293F] text-white border-[#00293F]`).

### Tablero Kanban, Alertas, Estados Vacíos y Skeletons
- **Tarjetas Kanban (`KanbanBoard.tsx`):** `rounded-xl border border-[#D8E2EA] bg-white p-3.5 space-y-2.5 hover:border-[#00293F]/45 hover:shadow-sm`. Mientras se arrastra (`DragOverlay`): `border-[#FF7D05] shadow-xl ring-2 ring-[#FF7D05]/30 cursor-grabbing`.
- **Alertas inline:** `rounded-2xl border p-4 text-sm` (`rounded-xl p-3.5` dentro de formularios) con icono `AlertCircle`/`AlertTriangle`/`Info`/`CheckCircle2` y `role="alert"` (errores/advertencias) o `role="status"` (informativas/éxito).
- **Estados vacíos:** Caja `rounded-xl border border-dashed border-[#D8E2EA] bg-[#F9FCFE] p-6 text-center` con icono `h-8 w-8 text-slate-400`, título `text-sm font-semibold text-[#00293F]` y guía corta.
- **Skeletons (`loading.tsx`):** `role="status" aria-busy="true"` con bloques `animate-pulse` respetando exactamente la geometría final (`bg-[#00293F]/90` para el hero y `bg-white border-[#D8E2EA]` con barras `bg-slate-100`/`bg-slate-200` para tarjetas).

---

## 6. Visualización de Datos (Recharts), Iconografía y Formato Regional

### Iconografía (`lucide-react`)
- Se usa exclusivamente **`lucide-react`** (`iconLibrary: "lucide"` en `components.json`).
- Tamaños estándar: `h-3.5 w-3.5` (en botones compactos, headers de tabla y grips), `h-4 w-4` (en inputs, alertas, cards y botones estándar), `h-5 w-5` (navegación lateral y botón cerrar modal), `h-6`/`h-8`/`h-10` (estados vacíos).
- Todo icono puramente decorativo junto a texto debe llevar `aria-hidden="true"`.

### Paletas de Gráficos (`recharts`)
1. **Comparativo binario (ej. Horas Facturables vs. No Facturables):**
   - Serie principal / Facturable: `#00293F`
   - Serie secundaria / No facturable: `#FF7D05`
2. **Series categóricas por Área de Práctica (`AREA_CHART_COLORS`):**
   `['#00293F', '#0F4C6E', '#FF7D05', '#B85000', '#059669', '#334155', '#64748B']`
3. **Distribuciones por Estado:**
   - **Actividades:** `Por Iniciar` (`#64748B`), `En Estructuración` (`#0F4C6E`), `En Revisión` (`#FF7D05`), `Aprobado` (`#059669`), `Atrasado` (`#B42318`).
   - **Proyectos:** `Por Iniciar` (`#64748B`), `En Ejecución` (`#00293F`), `En Revisión` (`#FF7D05`), `Suspendido` (`#D97706`), `Finalizado` (`#059669`).
   - **Propuestas:** `En Elaboración` (`#475569`), `Enviada` (`#0F4C6E`), `En Negociación` (`#FF7D05`), `Aprobada` (`#059669`), `Rechazada` (`#B42318`), `Sin Respuesta` (`#94A3B8`).
4. **Estilo de componentes Recharts:**
   - `CartesianGrid`: `strokeDasharray="3 3" stroke="#E2E8F0"`
   - `XAxis` / `YAxis`: `tick={{ fontSize: 11, fill: '#334155' }}`
   - `Bar`: `radius={[6, 6, 0, 0]} maxBarSize={36}` (o `40`)
   - `Pie` (Donut): `innerRadius={52} outerRadius={88} paddingAngle={3}`
   - `Tooltip`: `contentStyle={{ borderRadius: '12px', borderColor: '#D8E2EA', fontSize: '12px' }}`

### Convenciones Regionales (`es-CO`)
- **Idioma HTML:** `<html lang="es">` y textos de UI en español profesional colombiano.
- **Zona horaria:** `America/Bogota` para fechas de corte, marcas de auditoría y cálculo del día actual (`Hoy`).
- **Moneda:** `Intl.NumberFormat('es-CO', { style: 'currency', currency: 'COP', maximumFractionDigits: 0 })` (y `notation: 'compact'` en ejes de gráficos).
- **Horas:** Formato decimal con 1 decimal y sufijo ` h` (`12.5 h`), incremento mínimo de captura `0.25 h`.

---

## 7. Accesibilidad (WCAG 2.1 AA) y Movimiento

- **Anillo de foco global de alto contraste:** Todo elemento interactivo enfocado por teclado (`:focus-visible`) muestra `outline: 3px solid var(--viable-orange); outline-offset: 2px;`.
- **Skip Link y lectores de pantalla:** `.skip-link` oculta visualmente con `.visually-hidden` hasta recibir `:focus-visible`, saltando directo a `#main-content` (`tabIndex={-1}`).
- **Modo Alto Contraste (`forced-colors: active`):** El ítem activo de navegación usa `outline: 2px solid Highlight; border-left: 4px solid Highlight;`.
- **Anuncios dinámicos:** Regiones `aria-live="polite"` para anunciar errores al salir de un campo (`onBlur`) y `role="alert"` / `role="status"` para respuestas de Server Actions.
- **Áreas táctiles mínimas:** Botones primarios y de cierre móvil `>= 40px`–`48px` (`h-10` / `h-11` / `min-h-11` / `min-h-12`); inputs `.viable-input` `>= 48px` (`52px` en pantallas táctiles).
- **Movimiento funcional y moderado:**
  - Transiciones breves (`150ms` en inputs, `transition-colors` en botones, `duration-300` en barras de progreso).
  - Respeto estricto a `prefers-reduced-motion`: el desplazamiento suave (`scroll-behavior: smooth`) del drawer móvil solo se activa dentro de `@media (prefers-reduced-motion: no-preference)`.

---

## 8. Guía de Portabilidad para Nuevos Proyectos VIABLE

### Stack Base Recomendado
- **Framework:** Next.js (App Router, carpeta en raíz sin `src/`) + React + TypeScript (`strict: true`).
- **Gestor de paquetes:** `pnpm`.
- **Estilos y UI:** Tailwind CSS v4 + `shadcn/ui` (`style: "base-nova"`, `@base-ui/react`, `lucide-react`, `class-variance-authority`, `tw-animate-css`).
- **Gráficos:** `recharts`.

### Checklist para Replicar este Diseño en un Nuevo Proyecto
1. **Copiar tokens y estilos globales:** Llevar [`app/globals.css`](app/globals.css) al nuevo proyecto (conservando `:root`, `@theme inline`, `.viable-input`, `.viable-field-error`, `.viable-page-title`, `.scorecard-grid`, `.viable-drawer`, `dialog.viable-modal` y `.viable-responsive-table`).
2. **Configurar fuentes e idioma:** Replicar [`app/layout.tsx`](app/layout.tsx) con `<html lang="es">`, las variables de `Geist`, `Plus_Jakarta_Sans`, `Newsreader` y `Geist_Mono`, y `body` con `bg-[#F4F8FB] text-[#00293F] font-sans`.
3. **Alinear `shadcn/ui`:** Mantener [`components.json`](components.json) con `"style": "base-nova"`, `"iconLibrary": "lucide"` y `"cssVariables": true`.
4. **Portar el núcleo visual de marca y layout:**
   - [`components/brand/ViableLogo.tsx`](components/brand/ViableLogo.tsx)
   - [`components/layout/PlatformShell.tsx`](components/layout/PlatformShell.tsx)
   - [`components/layout/SidebarNav.tsx`](components/layout/SidebarNav.tsx)
   - [`components/layout/MobileNavDrawer.tsx`](components/layout/MobileNavDrawer.tsx)
5. **Adaptar navegación y paleta de estados:** Definir las rutas del nuevo proyecto y reutilizar las mismas clases de badges, semáforos y gráficos `recharts` descritas en las secciones 5 y 6.

### Reglas Rápidas: Hacer vs. No Hacer
| Hacer (Mantener identidad VIABLE) | No Hacer (Evitar desviaciones) |
| :--- | :--- |
| Usar `#F4F8FB` como lienzo, `#FFFFFF` en tarjetas y `#00293F` en navegación/tablas | Usar fondos grises genéricos (`bg-gray-100`) o activar modo oscuro por defecto |
| Combinar `Newsreader` (`font-serif`) en títulos `h1`/modales con `Geist` en UI y `Geist Mono` en datos | Usar `font-sans` para títulos hero o fuentes sin soporte tabular para cifras/horas |
| Usar texto `#00293F` sobre botones `#FF7D05`, y `#B85000` para texto naranja sobre blanco | Poner texto blanco sobre `#FF7D05` o texto `#FF7D05` sobre fondo blanco |
| Mantener radios `rounded-2xl` (cards/modales), `rounded-xl` (inputs) y `rounded-full` (CTAs/pills) | Mezclar esquinas cuadradas (`rounded-none`) o radios inconsistentes por módulo |
| Usar `<dialog className="viable-modal">` y `.viable-responsive-table` con `@container` | Construir modales sin bloqueo de scroll o tablas que desborden en móvil |
