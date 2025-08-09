    def _get_gpt_analysis(self,
                            market_context: Dict,
                            technical_signals: Dict,
                            hf_analysis: Dict,
                            news_data: Optional[List[str]],
                            patterns: Dict) -> Dict:
        """
        Gets analysis using the standard GPT model.

        Args:
            market_context (Dict): Market context.
            technical_signals (Dict): Technical market signals.
            hf_analysis (Dict): Advanced sentiment analysis.
            news_data (Optional[List[str]]): News texts.
            patterns (Dict): Detected technical patterns.

        Returns:
            Dict: Analysis provided by GPT.
        """
        try:
            prompt = self._create_critical_analysis_prompt(
                market_context,
                technical_signals,
                hf_analysis,
                news_data,
                patterns
            )
            logger.debug("Creating prompt for critical analysis (DeepSeek R1 via Hyperbolic endpoint).")

            payload = {
                "model": "deepseek-ai/DeepSeek-R1",
                "messages": [
                    {
                        "role": "system",
                        "content": "Perform a critical analysis of the market situation based on the provided data."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                "temperature": 0.3,
                "max_tokens": self.max_tokens
            }
            headers = {
                "Authorization": f"Bearer {self.hyperbolic_token}",
                "Content-Type": "application/json"
            }
            import requests
            response = requests.post(self.hyperbolic_endpoint, json=payload, headers=headers, timeout=30)
            response.raise_for_status()
            result_json = response.json()
            content = result_json["choices"][0]["message"]["content"]
            # Use the same parsing as other methods
            result = self._parse_gpt_analysis_response({"choices": [{"message": {"content": content}}]})
            return result

        except Exception as e:
            logger.error(f"Error in standard GPT analysis: {e}", exc_info=True)
            return {}
    
    # ---- FINAL ----