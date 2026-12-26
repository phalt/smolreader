def version() -> str:
    from importlib import metadata

    return metadata.version("smolreader")
