# Project UML Diagrams

## 1. Class Diagram - Core Models & Factory

```mermaid
classDiagram
    class WebPage {
        +str url
        +str html
        +int depth
        +str title
        +str text
        +list links
        +list images
        +str page_type
        +Parser parser
        +parse()
        +info() dict
    }

    class ArticlePage {
        +str page_type = "article"
    }

    class ProductPage {
        +str page_type = "product"
        +str price
        +parse()
        +extract_price() str
    }

    class GalleryPage {
        +str page_type = "gallery"
    }

    class PageFactory {
        +str PRODUCT_KEYWORD
        +int MIN_GALLERY_IMAGES
        +Parser parser
        +create(url, html, depth) WebPage
    }

    WebPage <|-- ArticlePage
    WebPage <|-- ProductPage
    WebPage <|-- GalleryPage
    PageFactory ..> WebPage : creates
    PageFactory ..> ArticlePage : creates
    PageFactory ..> ProductPage : creates
    PageFactory ..> GalleryPage : creates
    WebPage --> Parser : uses
```

## 2. Class Diagram - Parser (Strategy Pattern)

```mermaid
classDiagram
    class ParseStrategy {
        <<abstract>>
        +get_title(html) str
        +get_links(html) list
        +get_images(html) list
        +get_text(html) str
    }

    class RegexStrategy {
        +get_title(html) str
        +get_links(html) list
        +get_images(html) list
        +get_text(html) str
    }

    class BeautifulSoupStrategy {
        -str _current_html
        -BeautifulSoup _soup
        +get_title(html) str
        +get_links(html) list
        +get_images(html) list
        +get_text(html) str
        -_get_soup(html) BeautifulSoup
    }

    class Parser {
        +ParseStrategy strategy
        +get_title(html) str
        +get_links(html) list
        +get_images(html) list
        +get_text(html) str
    }

    ParseStrategy <|-- RegexStrategy
    ParseStrategy <|-- BeautifulSoupStrategy
    Parser --> ParseStrategy : delegates to
```

## 3. Class Diagram - Crawler & Security

```mermaid
classDiagram
    class Security {
        +str start_url
        +str domain
        +set visited
        +Lock lock
        +RobotFileParser robots
        -_load_robots(url) RobotFileParser
        +allowed(url) bool
        +scheme_ok(scheme) bool
        +visit(url) bool
        +is_visited(url) bool
    }

    class Crawler {
        +str start_url
        +int max_depth
        +int max_links_per_page
        +int thread_count
        +int timeout
        +Queue q
        +Security security
        +Parser parser
        +list pages
        +int failed
        +dict graph
        -_normalize(base, link) str
        -_download(url) str
        +worker()
        -_process(url, depth)
        +start() list
    }

    class PageFactory {
        +create(url, html, depth) WebPage
    }

    Crawler --> Security : uses
    Crawler --> PageFactory : uses
    Crawler --> Parser : uses
```

## 4. Class Diagram - Analytics

```mermaid
classDiagram
    class SiteGraph {
        +dict graph
        +from_dict(graph) dict
        +build(pages) dict
        +to_dict() dict
        +nodes() list
        +edges() list
    }

    class calculate_pagerank {
        <<function>>
        +graph dict
        +damping float
        +iterations int
        +returns list~tuple~
    }

    SiteGraph ..> calculate_pagerank : feeds graph to
```

## 5. Class Diagram - Organizer

```mermaid
classDiagram
    class FileOrganizer {
        +str output_dir
        +str articles_dir
        +str products_dir
        +str images_dir
        +dict _seen
        +Lock _lock
        -_ensure_dirs()
        -_slug(url) str
        -_name(url, ext) str
        -_img_ext(url) str
        +save(page)
        +save_all(pages)
        +write_sitemap(graph)
        +write_pagerank(ranked)
        +write_report(stats)
    }

    class WebPage {
        +str url
        +str page_type
        +str title
        +str text
        +list images
    }

    FileOrganizer ..> WebPage : saves
```

## 6. Class Diagram - Logger (Singleton)

```mermaid
classDiagram
    class SystemLogger {
        -SystemLogger _instance
        -Lock _lock
        +__new__(cls) SystemLogger
        -_setup(output_dir)
        +get_logger(name) Logger
    }

    class setup_logging {
        <<function>>
        +output_dir str
    }

    class get_logger {
        <<function>>
        +name str
        +returns Logger
    }

    SystemLogger ..> setup_logging : called by
    SystemLogger ..> get_logger : called by
```

## 7. Component Diagram - High-Level Architecture

```mermaid
graph TB
    subgraph Entry
        MAIN[main.py<br/>CLI + Argparse]
    end

    subgraph Core
        CRAWLER[crawler.py<br/>Crawler + Security<br/>Threading + Queue]
        PARSER[parser.py<br/>Parser + Strategy<br/>Regex / BeautifulSoup]
        FACTORY[factory.py<br/>PageFactory]
        MODELS[models.py<br/>WebPage + Subclasses]
    end

    subgraph Analytics
        ANALYTICS[analytics.py<br/>SiteGraph + PageRank]
    end

    subgraph Storage
        ORGANIZER[organizer.py<br/>FileOrganizer<br/>articles/ products/ images/]
    end

    subgraph Infrastructure
        LOGGER[logger.py<br/>SystemLogger Singleton<br/>RotatingFileHandler]
    end

    MAIN --> CRAWLER
    MAIN --> ANALYTICS
    MAIN --> ORGANIZER
    MAIN --> LOGGER

    CRAWLER --> PARSER
    CRAWLER --> FACTORY
    CRAWLER --> SECURITY[Security<br/>robots.txt + domain filter<br/>visited set + locks]
    CRAWLER --> LOGGER

    FACTORY --> MODELS
    FACTORY --> PARSER
    MODELS --> PARSER

    ORGANIZER --> LOGGER

    CRAWLER -->|pages list| MAIN
    CRAWLER -->|graph dict| MAIN
    MAIN -->|pages + graph| ANALYTICS
    MAIN -->|pages + ranked| ORGANIZER

    style MAIN fill:#e1f5fe
    style CRAWLER fill:#fff3e0
    style LOGGER fill:#f3e5f5
    style ORGANIZER fill:#e8f5e9
    style ANALYTICS fill:#fce4ec
```

## 8. Sequence Diagram - Crawl Flow

```mermaid
sequenceDiagram
    participant Main
    participant Crawler
    participant Security
    participant Parser
    participant Factory
    participant Organizer

    Main->>Crawler: Crawler(url, depth, max_links, threads)
    Main->>Crawler: start()

    Crawler->>Crawler: q.put((start_url, 0))
    Crawler->>Crawler: spawn N worker threads

    loop while queue not empty
        Worker->>Crawler: q.get()
        Crawler->>Security: allowed(url)
        Security-->>Crawler: True/False

        Crawler->>Security: visit(url)
        Security-->>Crawler: True/False

        alt allowed and not visited
            Crawler->>Parser: get_links/html/images/text
            Parser-->>Crawler: parsed data

            Crawler->>Factory: create(url, html, depth)
            Factory->>Parser: get_images, get_text
            Factory->>Factory: classify (product/gallery/article)
            Factory-->>Crawler: WebPage subclass

            Crawler->>Crawler: pages.append(page)
            Crawler->>Crawler: graph[url] = links

            alt depth < max_depth
                loop each link (up to max_links_per_page)
                    Crawler->>Security: allowed(full_url)
                    Crawler->>Crawler: q.put((full, depth+1))
                end
            end
        end
    end

    Crawler-->>Main: pages list

    Main->>Organizer: save_all(pages)
    Main->>Organizer: write_sitemap(graph)
    Main->>Organizer: write_pagerank(ranked)
    Main->>Organizer: write_report(stats)
```

## 9. Thread Model Diagram

```mermaid
graph LR
    subgraph Main Thread
        M[main.py]
    end

    subgraph Queue
        Q[(URL Queue<br/>thread-safe)]
    end

    subgraph Worker Pool
        W1[Worker 1]
        W2[Worker 2]
        W3[Worker N]
    end

    subgraph Shared State
        V[Visited Set<br/>+ Lock]
        P[Pages List<br/>+ Lock]
        G[Graph Dict<br/>+ Lock]
        F[Failed Counter<br/>+ Lock]
    end

    M -->|put start_url| Q
    M -->|q.join| Q

    Q -->|get| W1
    Q -->|get| W2
    Q -->|get| W3

    W1 --> V
    W1 --> P
    W1 --> G
    W1 --> F
    W2 --> V
    W2 --> P
    W2 --> G
    W2 --> F
    W3 --> V
    W3 --> P
    W3 --> G
    W3 --> F

    W1 -->|put new urls| Q
    W2 -->|put new urls| Q
    W3 -->|put new urls| Q

    style Q fill:#fff3e0
    style V fill:#ffcdd2
    style P fill:#c8e6c9
    style G fill:#bbdefb
    style F fill:#f8bbd0
```
