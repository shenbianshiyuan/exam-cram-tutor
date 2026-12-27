# Third-Party Notices（第三方组件声明）

本项目自身的代码与文档采用根目录 `LICENSE` 中的 **MIT License**。生成的 HTML 教程在运行时从外部 CDN 加载以下第三方开源库（本 skill 包内**不捆绑**其代码文件），其权利与许可以各自许可证为准：

## MathJax 3.2.2

- **加载方式**：生成的 HTML 通过 `<script src="https://cdn.jsdelivr.net/npm/mathjax@3.2.2/es5/tex-svg.js" integrity="sha384-KKWa9jJ1MZvssLeOoXG6FiOAZfAgmzsIIfw8BXwI9+kYm0lPCbC6yTQPBC00F1/L" crossorigin="anonymous">` 从 jsDelivr CDN 加载固定版本 3.2.2（带 Subresource Integrity 哈希校验），skill 包与构建脚本均不内联、不打包其压缩代码。
- **项目主页**：https://www.mathjax.org/ （源码仓库：https://github.com/mathjax/MathJax ，npm 包 `mathjax@3.2.2`）
- **版权所有**：The MathJax Project contributors
- **许可证**：Apache License, Version 2.0（原文见 [`LICENSES/Apache-2.0.txt`](LICENSES/Apache-2.0.txt)，与上游 `mathjax@3.2.2/LICENSE` 逐字一致）

Licensed under the Apache License, Version 2.0 (the "License"); you may not use this file except in compliance with the License. You may obtain a copy of the License at

    http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software distributed under the License is distributed on an "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
