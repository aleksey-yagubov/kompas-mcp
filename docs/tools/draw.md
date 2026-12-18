# draw

Создать примитив в эскизе. line: x1,y1,x2,y2; circle: x,y,radius; rectangle: x,y,width,height; arc: x,y,radius,start_angle,end_angle. мм/градусы.

## Аргументы

```json
{
  "type": "object",
  "properties": {
    "sketch_id": {
      "type": "string"
    },
    "kind": {
      "type": "string",
      "enum": [
        "line",
        "circle",
        "rectangle",
        "arc"
      ]
    },
    "parameters": {
      "type": "object"
    },
    "style": {
      "type": "integer",
      "minimum": -1,
      "description": "Нативный номер стиля: 1 основная, 2 тонкая, 3 осевая, 4 штриховая, 5 обрыва, 6 вспомогательная, 7 утолщённая, 8 пунктир 2, 9 штриховая основная, 10 осевая основная, 11 тонкая для штриховки, 12–25 ISO, 26 пунктирная; -1 скрытая кривая, 0 невидимая для таблицы. Пользовательский стиль должен существовать в документе. При создании по умолчанию 1; при редактировании неуказанный стиль сохраняется."
    }
  },
  "required": [
    "sketch_id",
    "kind",
    "parameters"
  ],
  "additionalProperties": false
}
```

## Использование и проверки

Выбранный документ задаётся select_document; переключение вкладки пользователем не меняет его. Читайте guides/workflow.md и guides/verification.md. Геометрия: guides/modeling.md; камера: guides/images.md; свойства и диагностика: guides/properties.md.

В результатах проверяйте ok и checks. passed — конкретная проверка выполнена, failed — обнаружена ошибка, unavailable — проверка недоступна, observed — только наблюдение. Ошибка не означает отката. Сохранение выполняется отдельно. После существенного изменения запросите render_view.
