extends Control

func _ready() -> void:
    var status_label := get_node_or_null("Status") as Label
    if status_label != null:
        status_label.text = "هسته شبیه‌سازی آماده است؛ قوانین عددی هنوز پیکربندی نشده‌اند."
