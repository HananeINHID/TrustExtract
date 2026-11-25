def reconstruct(pseudonymized_text: str, table: dict[str, str]) -> str:
    inverted = {placeholder: original for original, placeholder in table.items()}
    result = pseudonymized_text
    for placeholder, original in inverted.items():
        result = result.replace(placeholder, original)
    return result
