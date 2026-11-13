# P02 — проверяемые свидетельства

Core tests: `tests/test_code_mode_p02.py`. Запуск обычным CPython: `python -B -m unittest discover -s tests -p "test_*.py" -v`. Maya не импортируется core suite. Числовые ожидаемые значения рассчитываются отдельно от reducers: фильтрующий threshold и суммы исходных integer records; compare oracle содержит вручную заданные changed/added/removed keys. Это независимые oracle assertions, а не независимое FRIDAY review.

Финальный suite:214/214 PASS,0 skipped, включая26 P02 tests. Остальные188 — inherited/P01 checks. Полный log поставляется отдельно.

Проверяются20/50 dependencies, source errors вне selected rows, NOT_CHECKED, paging/projection/filter details, session/generation/TTL/close revocation, duplicate source/compare identity, exact sum выше float precision, empty selection, pre-dispatch admission, memory/intermediate/response limits, cancellation, late ACK/no-redispatch и audit CAS reconstruction. Stdio subprocess test исполняет summary и selective detail query. P01 OS tests продолжают проверять actual Windows memory/process/deadline boundary.

`tools/code_mode_p02_rpc_qa.py` использует unchanged exact-pinned installed Service/Companion на своём ephemeral port.10 проверок: session-bound status, invalid bearer, invalid Origin, one async request, busy rejection, own cancellation, observed terminal, no redispatch, отсутствующий Python route, foreign session revocation. Fake ledger и cancellation recorder не являются live asset/scene validation. На рабочий17557 запросов нет.

`tools/code_mode_p02_qa.py` запускает fixed native worker. Real scene copy:168polygons/360points. Stress fixture:24 planes с independently expected polygon count `(10+i)^2`, всего12244polygons/13300points. Plane0 имеет пустой дополнительный UV set и100 unmapped faces;20/50 filters исключают его из selected rows, но coverage обязан сохранить100. Details возвращают исходные rows точно. Compare двух повторных чтений equal=true и не удваивает findings.

Native before/after fingerprint охватывает points, connectivity, normals, UV coordinates/assignments по каждому set, world matrices/UUID, material assignments/file-node observations, node names, time/selection/modified. Копия файла и source также сверяются поSHA. Это не snapshot каждого plug-in attribute. Нет GUI/visual PASS или production acceptance.

Финальные authoritative receipts и raw samples перечислены в BENCHMARK.md. Предварительные неуспешные fixture runs сохранены отдельно; в первом stress runner был исправлен выбор mesh shape вместо construction-history node. Он не затрагивал рабочую Maya или source scene. Финальные runs проходят после исправления.
