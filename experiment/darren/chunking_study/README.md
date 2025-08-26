## Research Journal 

Introduction:
LLM's have the potential to be deployed as agents in office settings because they are well equiped to handle basic tasks with 1-4 steps - especially tasks like data entry and synethsesis.

However, LLMs do not take structured data well because most of them are trained on plain text. In the legal, engineering, and accounting world, tables and graphs are essential for analysis. How will tables and other forms of structured data be treated?? 

### Discussing the Role of Python Libraries For Markdown Conversion

Python libraries such as `pdfminer.six` and `pdfplumber` offer developers the ability to programmatically extract text and tables from PDF files.

**

Table 1: Comparison of Open-Source PDF Table Processing Libraries

  

|   |   |   |   |   |   |   |
|---|---|---|---|---|---|---|
|Library Name|Key Features|Handling of Complex Tables|OCR Dependency|Output Formats|Ease of Use|Relevant Snippet IDs|
|pdfplumber|Text and table extraction, good for complex structures|Good|Optional (relies on other libraries for OCR)|CSV, JSON, list of lists|Medium|6, 33|
|Camelot|Specialized table extraction from text-based PDFs|Moderate (better for simpler tables)|No|CSV, JSON, Excel, pandas DataFrames|High|13, 33|
|PyPDF2|Basic PDF manipulation, text and metadata extraction|Limited table extraction capabilities|Optional (relies on other libraries for OCR)|Text, list of strings|High|13|
|Nougat|End-to-end parsing, good table detection and caption extraction|Good|Built-in|Markdown (LaTeX format for tables)|Medium|10|
|DocLing|AI-based parsing, advanced PDF understanding|Excellent|Built-in|Markdown, JSON|Medium|13|



**
---
## Method
We extract plain text that is close to the visual form of the given pdfs. 

Our method preserves order, and is element-aware. The main offering of this study will be in overriding extract_text method from pdfplumber.

Since the attention mechanism of LLM's takes the each token of the query in parallel, it is possible that this format can accurately convey the contents of the pdf clearly to the perception of the LLM, but that depends on it's exposure to such formats in pre-training.

For now, we will work with plain text and append a `git formatted markdown grid` wherever a table is shown in the pdf.

For this study, our pipeline is mostly hacked together. I manually supply plain-text contexts in the prompt when asking the LLM about a table. Please see chunk_nodes.ipynb for results. 
To run a test, place a json in the test folder, and run test.py. Looks for test results in ./results.

TODO: test performance of RAG as a system.

In the future, similar work may include gauging markdown, html, and, and json formats perception of LLMs.

## Analysis
See `./results`
## Final Report: 
there is not hope for programatic pdf element extraction becuase the underlying elements of the pdf are messy. The best case we can hope for is for a visual semantic understanding.

Aside from the general messiness, this module still has some fundamental problems with trying to serialize pdfs including:
    - tables with images in them
    - text with images in the background.
In order to linearize such documents, we would need to come up with more comprehensive frameworks for understanding documents, and this work require tremenndous work.

Conclusion: lots of work required for universal comprehensive document conversion.

Results are listed below.
## Future Discussion
...
