use std::{fs::File, io::Read, path::Path};
pub struct Sheet {
    pub name: String,
    pub rows: Vec<Vec<String>>,
    pub formulas: usize,
}
pub fn read(path: &Path) -> Result<Vec<Sheet>, Box<dyn std::error::Error>> {
    let mut zip = zip::ZipArchive::new(File::open(path)?)?;
    fn xml(
        zip: &mut zip::ZipArchive<File>,
        path: &str,
    ) -> Result<String, Box<dyn std::error::Error>> {
        let mut s = String::new();
        zip.by_name(path)?.read_to_string(&mut s)?;
        Ok(s)
    }
    let shared = if let Ok(s) = xml(&mut zip, "xl/sharedStrings.xml") {
        let d = roxmltree::Document::parse(&s)?;
        d.descendants()
            .filter(|n| n.tag_name().name() == "si")
            .map(|n| {
                n.descendants()
                    .filter(|c| c.tag_name().name() == "t")
                    .filter_map(|c| c.text())
                    .collect::<String>()
            })
            .collect::<Vec<_>>()
    } else {
        Vec::new()
    };
    let book = xml(&mut zip, "xl/workbook.xml")?;
    let doc = roxmltree::Document::parse(&book)?;
    let relations = xml(&mut zip, "xl/_rels/workbook.xml.rels")?;
    let rel = roxmltree::Document::parse(&relations)?;
    let mut result = Vec::new();
    for node in doc.descendants().filter(|n| n.tag_name().name() == "sheet") {
        let name = node.attribute("name").ok_or("sheet name")?.to_string();
        let id = node
            .attributes()
            .find(|a| a.name() == "id")
            .ok_or("sheet relation")?
            .value();
        let target = rel
            .descendants()
            .find(|r| r.attribute("Id") == Some(id))
            .and_then(|r| r.attribute("Target"))
            .ok_or("sheet target")?;
        let path = if target.starts_with('/') {
            target.trim_start_matches('/').to_string()
        } else {
            format!("xl/{target}")
        };
        let text = xml(&mut zip, &path)?;
        let data = roxmltree::Document::parse(&text)?;
        let formulas = data
            .descendants()
            .filter(|n| n.tag_name().name() == "f")
            .count();
        let mut rows = Vec::new();
        for row in data.descendants().filter(|n| n.tag_name().name() == "row") {
            let mut values = Vec::new();
            for cell in row.children().filter(|n| n.tag_name().name() == "c") {
                let coord = cell.attribute("r").ok_or("cell address")?;
                let col = coord
                    .bytes()
                    .take_while(u8::is_ascii_alphabetic)
                    .fold(0usize, |n, c| n * 26 + (c - b'A' + 1) as usize)
                    - 1;
                values.resize(values.len().max(col + 1), String::new());
                let text = cell
                    .descendants()
                    .filter(|n| matches!(n.tag_name().name(), "v" | "t"))
                    .filter_map(|n| n.text())
                    .collect::<String>();
                values[col] = if cell.attribute("t") == Some("s") {
                    shared[text.parse::<usize>()?].clone()
                } else {
                    text
                };
            }
            rows.push(values);
        }
        result.push(Sheet {
            name,
            rows,
            formulas,
        });
    }
    Ok(result)
}
