const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
require('dotenv').config();

class ScraperBot {
  constructor(config = {}) {
    this.browser = null;
    this.context = null;
    this.page = null;
    this.config = {
      headless: config.headless !== false,
      timeout: config.timeout || 30000,
      userAgent: config.userAgent || 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
      ...config
    };
    this.data = [];
  }

  async init() {
    try {
      console.log('🚀 Iniciando navegador...');
      this.browser = await chromium.launch({
        headless: this.config.headless
      });

      this.context = await this.browser.newContext({
        userAgent: this.config.userAgent
      });

      this.page = await this.context.newPage();
      console.log('✅ Navegador iniciado correctamente');
    } catch (error) {
      console.error('❌ Error al iniciar navegador:', error.message);
      throw error;
    }
  }

  async navigateTo(url) {
    try {
      console.log(`📍 Navegando a: ${url}`);
      await this.page.goto(url, { waitUntil: 'domcontentloaded' });
      console.log('✅ Página cargada');
    } catch (error) {
      console.error(`❌ Error al navegar a ${url}:`, error.message);
      throw error;
    }
  }

  async waitForElement(selector, timeout = this.config.timeout) {
    try {
      await this.page.waitForSelector(selector, { timeout });
      console.log(`✅ Elemento encontrado: ${selector}`);
    } catch (error) {
      console.error(`❌ Elemento no encontrado (${selector}):`, error.message);
      throw error;
    }
  }

  async extractData(selectors) {
    try {
      console.log('🔍 Extrayendo datos...');
      const data = await this.page.evaluate((sels) => {
        const result = {};
        Object.keys(sels).forEach(key => {
          const element = document.querySelector(sels[key]);
          result[key] = element ? element.innerText.trim() : null;
        });
        return result;
      }, selectors);
      
      this.data.push(data);
      console.log('✅ Datos extraídos:', data);
      return data;
    } catch (error) {
      console.error('❌ Error al extraer datos:', error.message);
      throw error;
    }
  }

  async extractMultipleItems(itemSelector, dataSelectors) {
    try {
      console.log(`🔍 Extrayendo múltiples elementos (${itemSelector})...`);
      
      const items = await this.page.evaluate(
        ({ itemSel, dataSels }) => {
          const elements = document.querySelectorAll(itemSel);
          const results = [];
          
          elements.forEach((element) => {
            const item = {};
            Object.keys(dataSels).forEach(key => {
              const el = element.querySelector(dataSels[key]);
              item[key] = el ? el.innerText.trim() : null;
            });
            results.push(item);
          });
          
          return results;
        },
        { itemSel: itemSelector, dataSels: dataSelectors }
      );
      
      this.data = this.data.concat(items);
      console.log(`✅ ${items.length} elementos extraídos`);
      return items;
    } catch (error) {
      console.error('❌ Error al extraer múltiples elementos:', error.message);
      throw error;
    }
  }

  async click(selector) {
    try {
      await this.page.click(selector);
      console.log(`✅ Clic en: ${selector}`);
      await this.page.waitForTimeout(1000); // Esperar a que se cargue
    } catch (error) {
      console.error(`❌ Error al hacer clic en ${selector}:`, error.message);
      throw error;
    }
  }

  async fillInput(selector, text) {
    try {
      await this.page.fill(selector, text);
      console.log(`✅ Completado: ${selector} = "${text}"`);
    } catch (error) {
      console.error(`❌ Error al completar ${selector}:`, error.message);
      throw error;
    }
  }

  async saveData(filename = 'output.json') {
    try {
      const filePath = path.join(__dirname, '..', 'output', filename);
      
      // Crear carpeta output si no existe
      const outputDir = path.dirname(filePath);
      if (!fs.existsSync(outputDir)) {
        fs.mkdirSync(outputDir, { recursive: true });
      }
      
      fs.writeFileSync(filePath, JSON.stringify(this.data, null, 2), 'utf-8');
      console.log(`💾 Datos guardados en: ${filePath}`);
    } catch (error) {
      console.error('❌ Error al guardar datos:', error.message);
      throw error;
    }
  }

  async takeScreenshot(filename = 'screenshot.png') {
    try {
      const filePath = path.join(__dirname, '..', 'output', filename);
      
      // Crear carpeta output si no existe
      const outputDir = path.dirname(filePath);
      if (!fs.existsSync(outputDir)) {
        fs.mkdirSync(outputDir, { recursive: true });
      }
      
      await this.page.screenshot({ path: filePath });
      console.log(`📸 Captura guardada en: ${filePath}`);
    } catch (error) {
      console.error('❌ Error al tomar captura:', error.message);
      throw error;
    }
  }

  async close() {
    try {
      if (this.page) await this.page.close();
      if (this.context) await this.context.close();
      if (this.browser) await this.browser.close();
      console.log('👋 Navegador cerrado');
    } catch (error) {
      console.error('❌ Error al cerrar navegador:', error.message);
    }
  }

  getData() {
    return this.data;
  }

  async delay(ms) {
    await this.page.waitForTimeout(ms);
  }
}

module.exports = ScraperBot;
