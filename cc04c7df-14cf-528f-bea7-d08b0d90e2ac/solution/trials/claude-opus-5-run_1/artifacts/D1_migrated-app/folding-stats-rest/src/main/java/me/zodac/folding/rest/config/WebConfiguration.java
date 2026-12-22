/*
 * MIT License
 *
 * Copyright (c) 2021-2022 zodac.me
 *
 * Permission is hereby granted, free of charge, to any person obtaining a copy
 * of this software and associated documentation files (the "Software"), to deal
 * in the Software without restriction, including without limitation the rights
 * to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
 * copies of the Software, and to permit persons to whom the Software is
 * furnished to do so, subject to the following conditions:
 *
 * The above copyright notice and this permission notice shall be included in all
 * copies or substantial portions of the Software.
 *
 * THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
 * IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
 * FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
 * AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
 * LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
 * OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
 * SOFTWARE.
 */

package me.zodac.folding.rest.config;

import me.zodac.folding.rest.interceptor.OptionsInterceptor;
import me.zodac.folding.rest.interceptor.SecurityInterceptor;
import me.zodac.folding.rest.interceptor.StateInterceptor;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.InterceptorRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

/**
 * {@link Configuration} for the REST layer, defining the interceptors that are applied to every request.
 *
 * <p>
 * The order of the interceptors is significant: a request that is both unauthorized and not permitted by the current
 * {@link me.zodac.folding.api.state.SystemState} is rejected as unauthorized.
 */
@Configuration
public class WebConfiguration implements WebMvcConfigurer {

    private final SecurityInterceptor securityInterceptor;
    private final StateInterceptor stateInterceptor;
    private final OptionsInterceptor optionsInterceptor;

    /**
     * Creates an instance of {@link WebConfiguration}.
     *
     * @param securityInterceptor the {@link SecurityInterceptor}
     * @param stateInterceptor    the {@link StateInterceptor}
     * @param optionsInterceptor  the {@link OptionsInterceptor}
     */
    public WebConfiguration(final SecurityInterceptor securityInterceptor,
                            final StateInterceptor stateInterceptor,
                            final OptionsInterceptor optionsInterceptor) {
        this.securityInterceptor = securityInterceptor;
        this.stateInterceptor = stateInterceptor;
        this.optionsInterceptor = optionsInterceptor;
    }

    @Override
    public void addInterceptors(final InterceptorRegistry registry) {
        registry.addInterceptor(securityInterceptor).addPathPatterns("/**");
        registry.addInterceptor(stateInterceptor).addPathPatterns("/**");
        registry.addInterceptor(optionsInterceptor).addPathPatterns("/**");
    }
}
