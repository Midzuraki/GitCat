# Как вызвать ошибки для проверки

Всё делается локально, без интернета: роль «GitHub» играет папка `remote.git`. Команды для Windows PowerShell.
Если у вас основная ветка называется `main`, а не `master`, везде ниже меняйте `master` на `main`
(ветку покажет `git branch --show-current`).

Запустите `gitcat tray` и держите окно GitCat открытым рядом: так видно, как реагирует котик.
Локальные состояния (разделы 1-4) котик замечает сам примерно за 3 секунды. Всё, что связано с GitHub
(разделы 5-7), замечается по кнопке «Проверить GitHub» или за 5 минут.

## 0. Подготовка (один раз)

```powershell
mkdir C:\temp\gc2; cd C:\temp\gc2
git init --bare remote.git
git clone remote.git alice
git clone remote.git bob
foreach ($n in "alice","bob") { git -C $n config user.name $n; git -C $n config user.email "$n@example.com" }
cd alice
Set-Content a.txt "line1"
git add .; git commit -m "init"; git push -u origin HEAD
cd ..\bob; git pull; cd ..
git clone remote.git carol
```

Сообщение «You appear to have cloned an empty repository» при клонировании пустого `remote.git` нормально.
Дальше работайте в папке `C:\temp\gc2\alice`: именно за ней должен следить котик (зайдите в неё в
терминале с подключённым хуком или выберите её через меню «Репозиторий»).

## 1. Detached HEAD (жёлтый)

```powershell
cd C:\temp\gc2\alice
git switch --detach
```
Вернуть: `git switch master`.

## 2. Git не знает, кто вы (жёлтый)

В **новой вкладке** терминала (настройка действует только в ней):

```powershell
"" | Set-Content $env:TEMP\empty.gitconfig
$env:GIT_CONFIG_GLOBAL = "$env:TEMP\empty.gitconfig"
gitcat check C:\temp\gc2\carol
```
Появится «Git не знает, кто вы». Чтобы увидеть это у котика, закройте основной `gitcat tray` и запустите
его из этой же вкладки, выбрав папку `carol` через меню «Репозиторий». Закрытие вкладки возвращает всё
обратно.

## 3. Расхождение с GitHub и конфликты (разделы 5-7 идут по цепочке)

Начните с того, что «второй студент» отправляет изменение:

```powershell
cd C:\temp\gc2\bob
Set-Content a.txt "bob-line"; git commit -am "bob"; git push
```

**5. Отстали от GitHub (жёлтый).** В окне GitCat нажмите «Проверить GitHub». Репозиторий `alice` получит
«На GitHub есть новые коммиты, которых у вас ещё нет».

**6. История разошлась (красный).**

```powershell
cd C:\temp\gc2\alice
Set-Content a.txt "alice-line"; git commit -am "alice"
```
Нажмите «Проверить GitHub» (или подождите несколько секунд, если проверка уже была): «История разошлась».
Попробуйте `git push`: git откажет, и этот текст можно вставить в поле «Разобрать текст ошибки git»
(подсказка: `$out = git push 2>&1 | Out-String; $out | Set-Clipboard`).

**3. Конфликт слияния (красный).**

```powershell
git pull --no-rebase
```
Файл `a.txt` в конфликте. Отменить: `git merge --abort`.

**4. Конфликт rebase (красный, другие инструкции).**

```powershell
git pull --rebase
```
Отменить: `git rebase --abort`.

**Решить по-настоящему:** `git pull --no-rebase`, откройте `a.txt`, оставьте нужную строку без маркеров
`<<<<<<<`, затем `git add a.txt; git commit -m "merge"; git push`. Котик снова станет спокойным.

## 7. Ветку на GitHub удалили (жёлтый)

```powershell
cd C:\temp\gc2\alice
git switch -c feature; Set-Content f.txt "f"; git add .; git commit -m f; git push -u origin feature
git push origin --delete feature
```
Нажмите «Проверить GitHub»: «Ветка на GitHub пропала». Убрать: `git switch master; git branch -D feature`.

## 8. Ошибки git push (разбор текста)

Эти ошибки видны только в выводе команды. Копируйте вывод в буфер (`| Set-Clipboard`) и вставляйте в
поле «Разобрать текст ошибки git» на вкладке «Ошибки» (или `gitcat check . --push-output $out`).

| Что проверяем | Команды (в `alice`, если не сказано иное) |
|---|---|
| Файл без коммита | `Set-Content new.txt "x"; $out = git push 2>&1 \| Out-String; $out \| Set-Clipboard` (в выводе будет «Everything up-to-date») |
| Нет upstream | `git switch -c feature2; $out = git push 2>&1 \| Out-String; $out \| Set-Clipboard` |
| Не то имя ветки | `$out = git push origin main 2>&1 \| Out-String; $out \| Set-Clipboard` (с ветки `master`) |
| Нет ни одного коммита | `mkdir ..\empty; cd ..\empty; git init; git remote add origin ..\remote.git; $out = git push -u origin master 2>&1 \| Out-String; $out \| Set-Clipboard` |
| Нет remote | `mkdir ..\norem; cd ..\norem; git init; Set-Content f "1"; git add .; git commit -m c; $out = git push 2>&1 \| Out-String; $out \| Set-Clipboard` |
| Опечатка в remote | `$out = git push orgin master 2>&1 \| Out-String; $out \| Set-Clipboard` |

Ошибки входа и «репозиторий не найден» без интернета и аккаунта не воспроизвести. Проверьте их вставкой
готового текста в то же поле:

```
remote: Invalid username or password.
fatal: Authentication failed for 'https://github.com/a/b.git/'
```
```
remote: Repository not found.
fatal: repository 'https://github.com/a/b.git/' not found
```

## Уборка

```powershell
cd C:\temp; Remove-Item -Recurse -Force gc2
```
