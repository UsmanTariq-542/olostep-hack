"""JSON schemas passed to Olostep's llm_extract. Identical to the schemas used to capture tests/fixtures."""

MENU_SCHEMA: dict = {
    "type": "object",
    "properties": {
        "restaurant": {
            "type": "string"
        },
        "rating": {
            "type": "string"
        },
        "review_count": {
            "type": "string"
        },
        "menu_items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string"
                    },
                    "description": {
                        "type": "string"
                    },
                    "size": {
                        "type": "string"
                    },
                    "price_pkr": {
                        "type": "string"
                    },
                    "category": {
                        "type": "string"
                    }
                }
            }
        },
        "deals": {
            "type": "array",
            "items": {
                "type": "string"
            }
        }
    }
}

REVIEWS_SCHEMA: dict = {
    "type": "object",
    "properties": {
        "overall_rating": {
            "type": "string"
        },
        "reviews": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "rating": {
                        "type": "string"
                    },
                    "date": {
                        "type": "string"
                    },
                    "text": {
                        "type": "string"
                    }
                }
            }
        }
    }
}
