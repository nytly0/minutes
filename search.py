from ddgs import DDGS


def search(text):
    results = DDGS().text(text, max_results=5)
    for result in results:
        return result
