# GitHub

## Вход через внешний браузер

```bash
gh auth login --hostname github.com --git-protocol https --web
```

GitHub CLI покажет одноразовый код и ссылку:

```text
! One-time code (XXXX-XXXX) copied to clipboard
Open this URL to continue in your web browser: https://github.com/login/device
```

1. Откройте `https://github.com/login/device` в любом браузере.
2. Войдите в GitHub.
3. Введите одноразовый код.
4. Подтвердите доступ для GitHub CLI.

Проверка:

```bash
gh auth status
```

## Создание репозитория и первый push

```bash
cd /home/diza/Проекты/veyoff
./scripts/github_setup.sh veyon-dualcursor private
```

Или вручную:

```bash
git init -b main
git add -A
git commit -m "Veyon DualCursor 2.1.0"
gh repo create veyon-dualcursor --private --source=. --remote=origin --push
```

Если репозиторий уже создан:

```bash
git remote add origin https://github.com/<USER>/veyon-dualcursor.git
git push -u origin main
```

## Что не попадёт в репозиторий

`.gitignore` исключает:

- `Veyon DualCursor.zip` и `src/` — исходный архив;
- `__pycache__`, `.pytest_cache`, `.ruff_cache`;
- `rust/veyon-core/target/`;
- `dist/`, `build/`, `*.spec` (кроме `scripts/*.spec`);
- логи и локальные конфиги.
