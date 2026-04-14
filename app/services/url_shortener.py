# -*- coding: utf-8 -*-
import requests
import json
import time
from datetime import datetime, timedelta

class URLShortener:
    """Serviço para encurtamento de URLs usando is.gd com cache e estatísticas"""
    
    def __init__(self):
        self.service_url = 'https://is.gd/create.php'
        self.cache = {}  # Cache: {url_longa: {'url_curta': '', 'timestamp': datetime}}
        self.stats = {
            'total_requests': 0,
            'successful_shortens': 0,
            'failed_shortens': 0,
            'cache_hits': 0,
            'timeout_errors': 0,
            'other_errors': 0
        }
        self.cache_ttl = timedelta(hours=24)  # Cache expira em 24 horas
    
    def encurtar_url(self, url_longa):
        """Encurta uma URL usando is.gd (gratuito e ilimitado) com cache"""
        self.stats['total_requests'] += 1
        
        # Verificar cache primeiro
        cached_result = self._get_from_cache(url_longa)
        if cached_result:
            self.stats['cache_hits'] += 1
            print(f"♻️  URL do cache: {cached_result}")
            return cached_result
        
        try:
            print(f"🔗 Encurtando URL: {url_longa[:80]}...")
            
            # Timeout mais curto para não travar o sistema
            response = requests.get(
                self.service_url,
                params={
                    'format': 'simple',  # Formato simple é mais confiável
                    'url': url_longa
                },
                timeout=5  # Timeout menor
            )
            
            if response.status_code == 200 and response.text.startswith('http'):
                url_curta = response.text.strip()
                
                # Salvar no cache
                self._add_to_cache(url_longa, url_curta)
                
                self.stats['successful_shortens'] += 1
                print(f"✅ URL encurtada com sucesso: {url_curta}")
                return url_curta
            else:
                self.stats['failed_shortens'] += 1
                print(f"⚠️ Resposta inesperada do serviço (status {response.status_code}), usando URL original")
                return url_longa
                
        except requests.exceptions.Timeout:
            self.stats['timeout_errors'] += 1
            self.stats['failed_shortens'] += 1
            print(f"⏰ Timeout ao encurtar URL, usando original")
            return url_longa
            
        except requests.exceptions.ConnectionError:
            self.stats['other_errors'] += 1
            self.stats['failed_shortens'] += 1
            print(f"🌐 Erro de conexão ao encurtar URL, usando original")
            return url_longa
            
        except Exception as e:
            self.stats['other_errors'] += 1
            self.stats['failed_shortens'] += 1
            print(f"❌ Erro ao encurtar URL: {str(e)}")
            return url_longa  # Retorna original em caso de erro
    
    def _get_from_cache(self, url_longa):
        """Recupera URL do cache se existir e não estiver expirada"""
        if url_longa in self.cache:
            cache_entry = self.cache[url_longa]
            if datetime.now() - cache_entry['timestamp'] < self.cache_ttl:
                return cache_entry['url_curta']
            else:
                # Remover entrada expirada
                del self.cache[url_longa]
        return None
    
    def _add_to_cache(self, url_longa, url_curta):
        """Adiciona URL ao cache"""
        self.cache[url_longa] = {
            'url_curta': url_curta,
            'timestamp': datetime.now()
        }
        # Limitar tamanho do cache (evitar memory leak)
        if len(self.cache) > 1000:
            self._cleanup_old_cache_entries()
    
    def _cleanup_old_cache_entries(self):
        """Remove entradas antigas do cache"""
        now = datetime.now()
        expired_keys = [
            key for key, value in self.cache.items()
            if now - value['timestamp'] > self.cache_ttl
        ]
        for key in expired_keys:
            del self.cache[key]
        print(f"🧹 Cache limpo: {len(expired_keys)} entradas removidas")
    
    def get_stats(self):
        """Retorna estatísticas de uso do encurtador"""
        stats = self.stats.copy()
        stats['cache_size'] = len(self.cache)
        stats['cache_ttl_hours'] = self.cache_ttl.total_seconds() / 3600
        stats['success_rate'] = (
            (stats['successful_shortens'] / stats['total_requests'] * 100) 
            if stats['total_requests'] > 0 else 0
        )
        stats['cache_hit_rate'] = (
            (stats['cache_hits'] / stats['total_requests'] * 100)
            if stats['total_requests'] > 0 else 0
        )
        return stats
    
    def clear_cache(self):
        """Limpa o cache completamente"""
        cache_size = len(self.cache)
        self.cache.clear()
        print(f"🗑️  Cache limpo: {cache_size} entradas removidas")
        return cache_size
    
    def debug_info(self):
        """Retorna informações de debug"""
        return {
            'cache_entries': len(self.cache),
            'cache_keys_sample': list(self.cache.keys())[:3] if self.cache else [],
            'service_url': self.service_url,
            'timestamp': datetime.now().isoformat()
        }

# Instância global para uso em todo o sistema
url_shortener = URLShortener()


# Funções auxiliares para debug e monitoramento
def get_url_shortener_stats():
    """Retorna estatísticas do encurtador para debug"""
    return url_shortener.get_stats()

def debug_url_shortening(test_url=None):
    """Função para testar o encurtamento"""
    if not test_url:
        test_url = "https://exemplo.com/trocar-senha?token=testetoken1234567890abcdef"
    
    print("🧪 DEBUG URL SHORTENER")
    print(f"URL de teste: {test_url}")
    
    start_time = time.time()
    result = url_shortener.encurtar_url(test_url)
    end_time = time.time()
    
    print(f"Resultado: {result}")
    print(f"Tempo de execução: {end_time - start_time:.2f}s")
    print(f"Estatísticas: {url_shortener.get_stats()}")
    
    return result