# Лабораторная работа 6. DevOps для Big Data

[Отчёт с результатами](Лабораторная%20работа%206.ipynb) · [Kubernetes](evidence/cluster.png) · [Grafana](evidence/grafana.png) · [Журнал тестов](evidence/load.txt)

Продолжаю собственный сценарий из предыдущих работ — оценку тяжести зарегистрированных ДТП. Он требует согласования с преподавателем. Цель для пакетного инференса — **cost efficiency > 85%**. Критерии для API в тесте — доступность от 99,9% и p99 ниже 100 мс.

## Запуск в Docker Desktop

Из папки `big_data/lab_06` в режиме Linux-контейнеров на x86-64 выполните

```powershell
docker compose up -d --build
```

Первый запуск требует интернета и занимает несколько минут. Проверял в Docker Desktop с 15,4 ГиБ доступной памяти. Compose создаёт отдельную сеть и кластер kind из трёх контейнеров. Только сервис инициализации получает сокет Docker для создания узлов и загрузки образов. Это даёт ему управление локальным Docker. Файл kubeconfig находится в томе Compose, текущий контекст kubectl на компьютере не меняется. Имена кластера и сети зарезервированы за этим стендом.

- [Статус Kubernetes](http://127.0.0.1:8060/) — локальная страница только для чтения.
- [Grafana](http://127.0.0.1:3060/d/lab06/lab) — три уровня мониторинга.
- [Prometheus](http://127.0.0.1:9096/alerts) — правила оповещений.

Генератор запускается автоматически. Дождитесь окончания двух серий по 15 секунд. Код 0 и блок `## METRICS ##` означают успешную проверку. Сервисы установки Helm завершаются после развёртывания, сами операторы продолжают работать внутри kind.

```powershell
docker compose logs -f load-generator
docker compose ps -a
docker compose exec monitor kubectl get pods -A
docker compose exec monitor kubectl get sparkapplications,flinkdeployments,hpa
docker compose exec -w /etc/prometheus prometheus promtool test rules test.yml
```

## Дополнительные испытания

Команды выполняются последовательно на работающем стенде. Тест отказа временно приостанавливает только второй рабочий узел и возобновляет его в блоке finally. Для отрицательного теста развёртывания задан заведомо недостижимый предел времени ответа. Его ожидаемый код выхода — 1.

```powershell
docker compose run --rm --no-deps load-generator
./failure.ps1
docker compose run --rm --no-deps deploy release.sh
docker compose run --rm --no-deps -e MAX_SECONDS=0 deploy release.sh
```

В [GitHub Actions](../.github/workflows/lab06.yml) развёртывание ограничено временным кластером runner. Проверка данных выполняется перед запуском. Воспроизвести её локально можно в отдельном окружении Python 3.12–3.13.

```powershell
python -m pip install -r requirements-version.txt
python version.py
python validate.py
dvc add cards.csv
dvc push
```

Версии Delta Lake хранятся во временной папке системы в `big_data_lab06_delta`. Локальное хранилище DVC находится в `big_data/_work/lab06/dvc`. После клонирования исходная выборка доступна в lab_05. Список версий восстанавливается повторным запуском скрипта. В Docker файлы из lab_05 копируются на этапе сборки. Ноутбук читает сохранённые результаты из evidence, для него достаточно pandas, matplotlib и Jupyter.

## Завершение

Узлы kind созданы отдельно от сервисов Compose. Для полного удаления учебного кластера вместе с его локальными PVC выполните команды ниже. Результаты в evidence сохранятся.

```powershell
docker compose run --rm --no-deps kubernetes -c "kind delete cluster --name accidents06"
docker compose down
```

В контрольном запуске эффективность инференса составила 89,54%. Оба профиля нагрузки прошли проверку. Это измерение вычислений ONNX на подготовленной матрице. Полная стоимость эксплуатации и длительная доступность требуют отдельного наблюдения.
