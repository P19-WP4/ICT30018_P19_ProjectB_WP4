/* Shared public model profiles for Model Tester and Experiments. Never store keys. */
(() => {
    'use strict';
    const storageKey = 'ict-project-b.model-profiles.v1';
    const fields = ['id', 'name', 'provider', 'model', 'base_url', 'api_mode', 'key_source', 'timeout', 'selected'];
    const providers = { openai: 'OpenAI', gemini: 'Google Gemini', compatible: 'OpenAI-compatible' };
    const apiModes = {
        openai: [['responses', 'Responses'], ['chat', 'Chat completions']],
        gemini: [['interactions', 'Interactions'], ['generate_content', 'Generate content']],
        compatible: [['chat', 'Chat completions'], ['responses', 'Responses']],
    };
    function publicProfile(profile) {
        return Object.fromEntries(fields.map(field => [field, profile[field]]));
    }
    function read(defaults, maximum = 50) {
        const saved = localStorage.getItem(storageKey);
        const profiles = saved === null ? defaults : JSON.parse(saved);
        if (!Array.isArray(profiles) || profiles.length > maximum || profiles.some(item =>
            !item || typeof item.id !== 'string' || !/^[A-Za-z0-9_-]{1,100}$/.test(item.id) ||
            !Object.hasOwn(providers, item.provider) || typeof item.model !== 'string' ||
            typeof item.name !== 'string' || typeof item.base_url !== 'string' ||
            !apiModes[item.provider].some(([mode]) => mode === item.api_mode) ||
            !['user', 'none', 'environment'].includes(item.key_source) ||
            typeof item.selected !== 'boolean' || !Number.isInteger(item.timeout) ||
            item.timeout < 10 || item.timeout > 600) ||
            new Set(profiles.map(item => item.id)).size !== profiles.length) {
            throw new Error('Saved model profiles could not be read. Open Model Tester to check your models.');
        }
        return profiles.map(publicProfile);
    }
    function save(profiles) {
        localStorage.setItem(storageKey, JSON.stringify(profiles.map(publicProfile)));
    }
    window.modelProfiles = { storageKey, providers, apiModes, publicProfile, read, save };
})();
