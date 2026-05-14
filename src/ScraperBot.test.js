const ScraperBot = require('./ScraperBot');

describe('ScraperBot', () => {
  let bot;

  beforeEach(() => {
    bot = new ScraperBot({
      headless: true,
      timeout: 10000
    });
  });

  afterEach(async () => {
    try {
      await bot.close();
    } catch (error) {
      // Ignorar errores al cerrar
    }
  });

  test('debería crear una instancia', () => {
    expect(bot).toBeDefined();
    expect(bot.config.headless).toBe(true);
  });

  test('debería tener métodos necesarios', () => {
    expect(typeof bot.init).toBe('function');
    expect(typeof bot.navigateTo).toBe('function');
    expect(typeof bot.extractData).toBe('function');
    expect(typeof bot.extractMultipleItems).toBe('function');
    expect(typeof bot.saveData).toBe('function');
    expect(typeof bot.close).toBe('function');
  });

  test('getData debería retornar un array', () => {
    expect(Array.isArray(bot.getData())).toBe(true);
  });

  test('debería poder inicializar', async () => {
    await bot.init();
    expect(bot.browser).toBeDefined();
    expect(bot.page).toBeDefined();
  }, 30000);

  test('debería navegar a una página', async () => {
    await bot.init();
    await bot.navigateTo('https://example.com');
    const title = await bot.page.title();
    expect(title).toBeDefined();
  }, 30000);
});
