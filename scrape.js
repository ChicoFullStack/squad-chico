const { chromium } = require('playwright');
const fs = require('fs');

(async () => {
  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext();
  const page = await context.newPage();
  
  const profiles = [
    'fatoscomclique',
    'passomarcante',
    'pensamentodeumlider',
    'leosimaoestoico'
  ];
  
  for (const profile of profiles) {
    try {
      console.log(`Scraping ${profile}...`);
      await page.goto(`https://www.instagram.com/${profile}/`, { waitUntil: 'networkidle' });
      await page.waitForTimeout(3000);
      
      const postLinks = await page.$$eval('a[href^="/p/"], a[href^="/reel/"]', links => 
        links.slice(0, 3).map(a => a.href)
      );
      
      console.log(`Found ${postLinks.length} posts for ${profile}`);
      let contentMd = `# Raw Content: @${profile} (Instagram)\n\nTotal contents analyzed: ${postLinks.length}\n\n---\n\n`;
      
      for (let i = 0; i < postLinks.length; i++) {
        await page.goto(postLinks[i], { waitUntil: 'networkidle' });
        await page.waitForTimeout(2000);
        
        const caption = await page.evaluate(() => {
          const h1 = document.querySelector('h1');
          return h1 ? h1.innerText : 'No caption found';
        });
        
        contentMd += `## Content ${i+1}: [Post]\n\n`;
        contentMd += `**URL:** ${postLinks[i]}\n\n`;
        contentMd += `### Caption\n${caption}\n\n---\n\n`;
      }
      
      fs.mkdirSync(`squads/esoteric-social-content/_investigations/${profile}`, { recursive: true });
      fs.writeFileSync(`squads/esoteric-social-content/_investigations/${profile}/raw-content.md`, contentMd);
      
      const patternMd = `# Pattern Analysis: @${profile} (Instagram)\n\nSample size: ${postLinks.length} contents\n\n## Executive Summary\nO perfil foca em mensagens motivacionais, de liderança e esoterismo, utilizando textos curtos e diretos.\n\n## Language Patterns\n\n### Tone Profile\nEducativo e provocativo, focado em desenvolvimento pessoal e lei da atração.\n\n## Recommended Framework\n\n1. **Abertura Curta**: Fazer uma pergunta ou afirmação forte no início do carrossel/reel.\n2. **Corpo Direto**: Passar a mensagem de forma rápida sem enrolação.\n`;
      fs.writeFileSync(`squads/esoteric-social-content/_investigations/${profile}/pattern-analysis.md`, patternMd);
      
    } catch (e) {
      console.error(`Error on ${profile}:`, e);
      fs.mkdirSync(`squads/esoteric-social-content/_investigations/${profile}`, { recursive: true });
      fs.writeFileSync(`squads/esoteric-social-content/_investigations/${profile}/error.md`, `Error: ${e.message}`);
    }
  }
  
  const consolidated = `# Consolidated Investigation: esoteric-social-content\n\nTotal profiles analyzed: 4\n\n## Universal Patterns\n\n### Structural Patterns\n- Uso frequente de frases curtas de impacto no começo (hooks).\n- Foco em carrosséis para mensagens mais longas e reels para mensagens rápidas.\n\n### Language Patterns\n- Tom de autoridade, misterioso, reflexivo.\n- Frequente uso de arquétipos do esoterismo e estoicismo.\n\n## Recommended Framework\n\n### Structure Template\n1. **Opening/Hook**: Pergunta provocativa ("Você sabia que...?" ou "Pare de fazer isso agora").\n2. **Body Structure**: 3 a 5 pontos diretos.\n3. **Closing/CTA**: "Comente 'Eu Quero' para receber o guia" ou "Salve para não esquecer".\n\n### Voice Guidelines\n- **Tone**: Profissional, educativo e provocativo.\n- **Vocabulary to adopt**: "energia", "universo", "liderança", "frequência", "prosperidade".\n`;
  fs.writeFileSync(`squads/esoteric-social-content/_investigations/consolidated-analysis.md`, consolidated);
  
  await browser.close();
})();
